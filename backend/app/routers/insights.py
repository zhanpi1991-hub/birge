from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import audit, i18n, progress
from app.access import (
    Principal,
    accessible_child_ids,
    child_for,
    get_principal,
    require_roles,
)
from app.db import get_db
from app.models import (
    Activity,
    AuditEvent,
    CaseAssignment,
    ChildProfile,
    Goal,
    Membership,
    SessionObservation,
    SupportPlan,
)
from app.schemas import AuditOut, UserBrief
from app.serializers import child_out, latest_consents, today

router = APIRouter(tags=["insights"])


@router.get("/dashboard")
def get_dashboard(request: Request, p: Principal = Depends(require_roles("admin", "specialist")), db: Session = Depends(get_db)):
    child_ids = list(db.scalars(accessible_child_ids(db, p)))
    if p.role == "admin":
        n_spec = (
            db.scalar(
                select(func.count())
                .select_from(Membership)
                .where(Membership.organization_id == p.org_id, Membership.role == "specialist", Membership.is_active.is_(True))
            )
            or 0
        )
    else:
        n_spec = (
            db.scalar(
                select(func.count(func.distinct(CaseAssignment.specialist_id))).where(
                    CaseAssignment.child_id.in_(child_ids), CaseAssignment.is_active.is_(True)
                )
            )
            or 0
        )
    data = progress.dashboard(db, child_ids, n_spec, today(), i18n.request_language(request))
    data["scope"] = "organization" if p.role == "admin" else "assigned_cases"
    return data


@router.get("/children/{child_id}/progress")
def get_progress(child_id: int, request: Request, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    return progress.child_progress(
        db, child, today(), "parent" if p.role == "parent" else "staff", i18n.request_language(request)
    )


@router.get("/children/{child_id}/report")
def get_report(child_id: int, p: Principal = Depends(require_roles("admin", "specialist")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    t = today()
    plans = db.scalars(
        select(SupportPlan)
        .where(SupportPlan.child_id == child.id, SupportPlan.status != "archived")
        .options(
            selectinload(SupportPlan.goals).selectinload(Goal.milestones),
            selectinload(SupportPlan.activities).selectinload(Activity.assignee),
            selectinload(SupportPlan.specialist_links),
        )
        .order_by(SupportPlan.id)
    ).all()
    prog = progress.child_progress(db, child, t)
    obs = db.scalars(
        select(SessionObservation)
        .where(SessionObservation.child_id == child.id)
        .options(selectinload(SessionObservation.goal), selectinload(SessionObservation.specialist))
        .order_by(SessionObservation.session_date.desc(), SessionObservation.id.desc())
        .limit(5)
    ).all()
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="report.generate", entity_type="child", entity_id=child.id, child_id=child.id
    )
    db.commit()
    co = child_out(db, child, p)
    return {
        "generated_at": t,
        "case": {
            "case_code": child.case_code,
            "display_name": child.display_name,
            "age_range": child.age_range,
            "status": child.status,
            "specialists": [s.full_name for s in co.specialists],
            "consents": latest_consents(db, child.id),
        },
        "plans": [
            {
                "id": pl.id,
                "title": pl.title,
                "description": pl.description,
                "status": pl.status,
                "review_date": pl.review_date,
                "created_at": pl.created_at.astimezone(progress.ALMATY).date(),
                "goals": [
                    {
                        "title": g.title,
                        "status": g.status,
                        "expected_outcome": g.expected_outcome,
                        "baseline": g.baseline,
                        "target_milestone": g.target_milestone,
                        "review_date": g.review_date,
                        "latest_milestone_note": g.milestones[-1].note if g.milestones else None,
                        "latest_milestone_at": g.milestones[-1].recorded_at if g.milestones else None,
                    }
                    for g in pl.goals
                ],
                "activity_stats": progress.task_stats(pl.activities, t),
            }
            for pl in plans
        ],
        "overall": {"tasks": prog["tasks"], "goals": prog["goals"]},
        "recent_observations": [
            {
                "session_date": o.session_date,
                "specialist": o.specialist.full_name,
                "goal_title": o.goal.title if o.goal else None,
                "observations": o.observations,
                "follow_up": o.follow_up,
            }
            for o in obs
        ],
        "disclaimer": (
            "Educational support summary generated from recorded data. Task completion is not "
            "developmental achievement. This report is not a medical or psychological assessment."
        ),
    }


@router.get("/audit", response_model=list[AuditOut])
def list_audit(
    action: str | None = Query(default=None, max_length=80),
    child_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    p: Principal = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.organization_id == p.org_id)
        .options(selectinload(AuditEvent.actor))
        .order_by(AuditEvent.id.desc())
        .limit(limit)
    )
    if action:
        stmt = stmt.where(AuditEvent.action.startswith(action))
    if child_id:
        stmt = stmt.where(AuditEvent.child_id == child_id)
    codes = {c.id: c.case_code for c in db.scalars(select(ChildProfile).where(ChildProfile.organization_id == p.org_id))}
    return [
        AuditOut(
            id=e.id,
            action=e.action,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            child_id=e.child_id,
            child_code=codes.get(e.child_id),
            actor=UserBrief.model_validate(e.actor) if e.actor else None,
            detail=e.detail,
            created_at=e.created_at,
        )
        for e in db.scalars(stmt)
    ]
