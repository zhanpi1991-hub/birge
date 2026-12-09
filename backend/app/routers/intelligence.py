"""Specialist Intelligence: analytics, insights, review workflow and drafts for one child.

Read access follows the existing case rules (admin: whole organization, specialist: assigned cases only; parents and
children are refused). Writing a review or approving a draft needs an assigned specialist with data-processing consent.
Nothing here changes a goal, plan or activity. Parent feedback text, administrative notes and the child's own
check-ins are deliberately not used.
"""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import ai_service, audit, i18n
from app import analytics as an
from app.access import Principal, child_for, child_for_clinical_write, get_principal, require_roles
from app.config import get_settings
from app.db import get_db, utcnow
from app.models import (
    ChildProfile,
    Goal,
    InsightReview,
    ReportNote,
    SessionObservation,
    SupportPlan,
)
from app.schemas import In
from app.serializers import today

router = APIRouter(tags=["intelligence"])

DEFINITIONS = {
    "due": "Activities with a due date inside the period (cancelled ones excluded).",
    "completed": "Due activities recorded as completed on or before the last day of the period.",
    "completion_rate": "completed ÷ due. Shown only when at least one activity was due.",
    "overdue": "Open activities whose due date has passed, as of today.",
    "comparison": "The period is compared with the immediately preceding period of the same length.",
    "evidence_window": "A goal has 'recent evidence' if an observation, a milestone entry or a completed linked activity is recorded inside this many days before the period end.",
    "timezone": "All dates are Kazakhstan (UTC+5) calendar dates.",
}
NOTICE = (
    "Calculated from recorded data. Task completion is not developmental achievement, and nothing on this page is a "
    "diagnosis, an assessment or a prediction. Insights are prompts for a specialist to review."
)


class Records:
    """Everything the engine needs for one child, as plain records (loaded once per request)."""

    def __init__(self, db: Session, child: ChildProfile):
        plans = db.scalars(
            select(SupportPlan)
            .where(SupportPlan.child_id == child.id, SupportPlan.status != "archived")
            .options(selectinload(SupportPlan.goals).selectinload(Goal.milestones), selectinload(SupportPlan.activities))
            .order_by(SupportPlan.id)
        ).all()
        self.plans = [an.PlanRec(pl.id, pl.title, pl.status, pl.review_date, len(pl.activities)) for pl in plans]
        self.goals = [
            an.GoalRec(g.id, g.title, g.status, g.review_date, g.baseline, g.target_milestone, pl.status)
            for pl in plans
            for g in pl.goals
        ]
        self.acts = [
            an.Act(a.id, a.title, a.goal_id, pl.id, a.due_date, a.status, a.created_at, a.completed_at)
            for pl in plans
            for a in pl.activities
        ]
        self.miles = [
            an.Mile(m.id, m.goal_id, m.status, m.recorded_at, m.note) for pl in plans for g in pl.goals for m in g.milestones
        ]
        rows = db.scalars(select(SessionObservation).where(SessionObservation.child_id == child.id)).all()
        self.obs = [an.Obs(o.id, o.session_date, o.goal_id, o.observations, o.follow_up) for o in rows]
        self.goal_by_id = {g.id: g for g in self.goals}


def _sensitive_terms(db: Session, child: ChildProfile, p: Principal) -> list[str]:
    """Names and codes that must never leave the server inside an external AI payload."""
    names = [child.display_name, child.case_code, p.user.full_name]
    names += [n for n in child.display_name.split() if len(n) > 2]
    names += [n for n in p.user.full_name.split() if len(n) > 2]
    from app.models import ParentChild, User  # local import: only needed here

    for u in db.scalars(select(User).join(ParentChild, ParentChild.parent_id == User.id).where(ParentChild.child_id == child.id)):
        names += [u.full_name, *[n for n in u.full_name.split() if len(n) > 2]]
    return names


def _period(date_from: date | None, date_to: date | None) -> an.Period:
    try:
        return an.make_period(date_from, date_to, today())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None


def _latest_reviews(db: Session, child_id: int) -> dict[str, InsightReview]:
    out: dict[str, InsightReview] = {}
    for r in db.scalars(
        select(InsightReview)
        .where(InsightReview.child_id == child_id)
        .options(selectinload(InsightReview.reviewed_by))
        .order_by(InsightReview.id)
    ):
        out[r.insight_key] = r  # ascending ids: the last one wins
    return out


def _review_out(r: InsightReview | None, current_refs: set[str]) -> dict | None:
    if r is None:
        return None
    return {
        "id": r.id,
        "reviewed_by": r.reviewed_by.full_name,
        "reviewed_at": r.created_at,
        "period_from": r.period_from,
        "period_to": r.period_to,
        "interpretation": r.interpretation,
        "follow_up": r.follow_up,
        "follow_up_due": r.follow_up_due,
        "follow_up_done": r.follow_up_done_at is not None,
        # True when the records behind the insight are not the ones that were reviewed
        "changed_since_review": set(r.evidence_ids) != current_refs,
    }


def _insights(rec: Records, p: an.Period, evidence_days: int, lang: str = "en") -> list[dict]:
    return an.build_insights(
        plans=rec.plans,
        goals=rec.goals,
        acts=rec.acts,
        obs=rec.obs,
        miles=rec.miles,
        p=p,
        today=today(),
        evidence_days=evidence_days,
        lang=lang,
    )


def _localized_comparison(cmp_: dict, lang: str) -> dict:
    return {**cmp_, "note": i18n.tr(lang, cmp_["note"])}


def _refs(insight: dict) -> set[str]:
    return {e["ref"] for e in insight["evidence"]}


@router.get("/children/{child_id}/intelligence")
def intelligence(
    request: Request,
    child_id: int,
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    evidence_days: int = Query(default=21, ge=7, le=90),
    compare: bool = True,
    p: Principal = Depends(require_roles("admin", "specialist")),
    db: Session = Depends(get_db),
):
    lang = i18n.request_language(request)
    child = child_for(db, p, child_id)
    per = _period(date_from, date_to)
    t = today()
    rec = Records(db, child)
    comp = an.completion(rec.acts, per, lang)

    goals = []
    for g in rec.goals:
        if g.plan_status == "archived":
            continue
        e = an.goal_evidence(g, rec.acts, rec.obs, rec.miles, per, evidence_days, lang)
        goals.append(
            {
                "id": g.id,
                "title": g.title,
                "status": g.status,
                "review_date": g.review_date,
                "review_reason": an.review_reason(g, t),
                "recent_evidence": len(e["recent"]),
                "last_evidence": e["last_evidence"],
                "has_recent_evidence": bool(e["recent"]),
                "milestones_in_period": [
                    {"id": m.id, "status": m.status, "date": an.local_date(m.at), "note": m.note}
                    for m in rec.miles
                    if m.goal_id == g.id and per.has(an.local_date(m.at))
                ],
            }
        )

    timeline = [
        {
            "kind": "observation",
            "id": o.id,
            "ref": f"observation:{o.id}",
            "date": o.day,
            "goal_id": o.goal_id,
            "text": an._short(o.text, 400),
            "follow_up": o.follow_up,
        }
        for o in rec.obs
        if per.has(o.day)
    ] + [
        {
            "kind": "milestone",
            "id": m.id,
            "ref": f"milestone:{m.id}",
            "date": an.local_date(m.at),
            "goal_id": m.goal_id,
            "text": an._short(m.note, 400),
            "follow_up": None,
            "status": m.status,
        }
        for m in rec.miles
        if per.has(an.local_date(m.at))
    ]
    timeline.sort(key=lambda x: (x["date"], x["id"]), reverse=True)

    reviews = _latest_reviews(db, child.id)
    insights = _insights(rec, per, evidence_days, lang)
    for i in insights:
        i["review"] = _review_out(reviews.get(i["key"]), _refs(i))

    _, status = ai_service.get_provider(get_settings().ai_provider)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="intelligence.read",
        entity_type="child",
        entity_id=child.id,
        child_id=child.id,
        detail={
            "from": per.start.isoformat(),
            "to": per.end.isoformat(),
            "observations": sum(1 for x in timeline if x["kind"] == "observation"),
        },
    )
    db.commit()
    return {
        "child": {"id": child.id, "case_code": child.case_code, "display_name": child.display_name},
        "as_of": t,
        "period": per.as_dict(),
        "previous_period": per.prior.as_dict(),
        "evidence_days": evidence_days,
        "completion": comp,
        "series": an.buckets(rec.acts, per),
        "overdue": an.overdue(rec.acts, t, lang),
        "comparison": _localized_comparison(an.compare(rec.acts, rec.obs, rec.miles, per), lang) if compare else None,
        "goals": goals,
        "timeline": timeline,
        "insights": insights,
        "definitions": {k: i18n.tr(lang, v) for k, v in DEFINITIONS.items()},
        "notice": i18n.tr(lang, NOTICE),
        "ai": {
            "configured": status.configured,
            "provider": status.provider,
            "is_ai": status.is_ai,
            "message": i18n.tr(lang, status.message),
        },
    }


# ------------------------------------------------------------------ review workflow
class ReviewIn(In):
    insight_key: str = Field(min_length=3, max_length=120)
    period_from: date
    period_to: date
    evidence_days: int = Field(default=21, ge=7, le=90)
    interpretation: str | None = Field(default=None, max_length=3000)
    follow_up: str | None = Field(default=None, max_length=1000)
    follow_up_due: date | None = None


@router.post("/children/{child_id}/insights/review", status_code=201)
def review_insight(child_id: int, data: ReviewIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    child = child_for_clinical_write(db, p, child_id)
    per = _period(data.period_from, data.period_to)
    rec = Records(db, child)
    found = next((i for i in _insights(rec, per, data.evidence_days) if i["key"] == data.insight_key), None)
    if found is None:  # only insights the server itself calculates for this child and period can be reviewed
        raise HTTPException(status_code=404, detail="Insight not found")
    r = InsightReview(
        child_id=child.id,
        insight_key=found["key"],
        insight_type=found["type"],
        period_from=per.start,
        period_to=per.end,
        evidence_ids=sorted(_refs(found)),
        interpretation=data.interpretation or None,
        follow_up=data.follow_up or None,
        follow_up_due=data.follow_up_due if data.follow_up else None,
        reviewed_by_id=p.id,
    )
    db.add(r)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="insight.review",
        entity_type="insight_review",
        entity_id=r.id,
        child_id=child.id,
        detail={"type": found["type"], "has_follow_up": bool(data.follow_up)},  # never the specialist's text
    )
    db.commit()
    r = _latest_reviews(db, child.id)[found["key"]]
    return _review_out(r, _refs(found))


@router.post("/children/{child_id}/insights/reviews/{review_id}/follow-up-done")
def follow_up_done(child_id: int, review_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    child = child_for_clinical_write(db, p, child_id)
    r = db.get(InsightReview, review_id)
    if r is None or r.child_id != child.id or not r.follow_up:
        raise HTTPException(status_code=404, detail="Review not found")
    if r.follow_up_done_at is None:
        r.follow_up_done_at = utcnow()
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="insight.follow_up_done",
            entity_type="insight_review",
            entity_id=r.id,
            child_id=child.id,
        )
        db.commit()
    return {"id": r.id, "follow_up_done": True}


# ------------------------------------------------------------------ drafts
class DraftIn(In):
    kind: Literal["summary", "report_section", "review_questions"]
    period_from: date | None = None
    period_to: date | None = None
    observation_ids: list[int] | None = Field(default=None, max_length=200)
    evidence_days: int = Field(default=21, ge=7, le=90)


@router.post("/children/{child_id}/drafts")
def make_draft(
    request: Request,
    child_id: int,
    data: DraftIn,
    p: Principal = Depends(require_roles("specialist")),
    db: Session = Depends(get_db),
):
    """Generate a DRAFT. It is returned, not stored; a specialist must edit and approve it before it is saved."""
    child = child_for(db, p, child_id)
    per = _period(data.period_from, data.period_to)
    rec = Records(db, child)
    selected = [o for o in rec.obs if per.has(o.day)]
    if data.observation_ids is not None:
        by_id = {o.id: o for o in rec.obs}
        if any(i not in by_id for i in data.observation_ids):
            raise HTTPException(status_code=404, detail="Observation not found")  # also hides other children's ids
        selected = [by_id[i] for i in dict.fromkeys(data.observation_ids)]
    t = today()
    insights = _insights(rec, per, data.evidence_days)
    goals_review = [
        {"title": g.title, "reason": an.review_reason(g, t)}
        for g in rec.goals
        if g.plan_status != "archived" and an.review_reason(g, t)
    ]
    ctx = ai_service.DraftContext(
        period=per,
        observations=selected,
        goals=rec.goals,
        insights=insights,
        completion=an.completion(rec.acts, per),
        comparison=an.compare(rec.acts, rec.obs, rec.miles, per),
        overdue_count=an.overdue(rec.acts, t)["count"],
        goals_needing_review=goals_review,
        gaps=[i for i in insights if i["type"] == "data_gap"],
        sensitive_terms=_sensitive_terms(db, child, p),
    )
    provider, _ = ai_service.get_provider(get_settings().ai_provider)
    draft = {
        "summary": provider.summarize_observations,
        "report_section": provider.draft_report_section,
        "review_questions": provider.suggest_review_questions,
    }[data.kind](ctx)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="draft.generate",
        entity_type="child",
        entity_id=child.id,
        child_id=child.id,
        detail={"kind": data.kind, "provider": draft.provider, "observations": len(selected)},
    )
    db.commit()
    out = draft.as_dict()
    out["label"] = i18n.tr(i18n.request_language(request), out["label"])
    return out


class ApproveIn(In):
    kind: Literal["summary", "report_section", "review_questions"]
    content: str = Field(min_length=1, max_length=8000)
    from_draft: bool = True


@router.post("/children/{child_id}/drafts/approve", status_code=201)
def approve_draft(child_id: int, data: ApproveIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Saves the specialist's (edited) text as a report note. Not shared with parents; sharing is a separate decision."""
    child = child_for_clinical_write(db, p, child_id)
    note = ReportNote(
        child_id=child.id,
        kind="review_questions" if data.kind == "review_questions" else "summary_draft",
        source="calculated_draft" if data.from_draft else "specialist",
        content=data.content,
        shared_with_parent=False,
        approved_by_id=p.id,
    )
    db.add(note)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="draft.approve",
        entity_type="report_note",
        entity_id=note.id,
        child_id=child.id,
        detail={"kind": data.kind, "from_draft": data.from_draft},
    )
    db.commit()
    return {"id": note.id, "kind": note.kind, "source": note.source, "shared_with_parent": False, "created_at": note.created_at}
