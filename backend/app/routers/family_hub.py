"""Parent Hub: what a parent can see and do for the child linked to them.

Every route here is parent-only and passes through ``child_for`` with the portal gate, so a consent withdrawal takes
effect on the very next request. Parents get an explicit allow-list of fields: no observations, no insight reviews,
no draft or unshared report, no specialist-only notes.
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.access import Principal, child_for, consent_granted, require_roles
from app.db import get_db, utcnow
from app.models import (
    Activity,
    CaseAssignment,
    ChildProfile,
    ConsentRecord,
    FamilyMessage,
    HelpRequest,
    ParentChild,
    Report,
    SupportPlan,
    User,
)
from app.reports import family_goal_ids
from app.routers.family import _help_out
from app.schemas import In
from app.serializers import latest_consents

router = APIRouter(tags=["parent-hub"])
DAILY_MESSAGE_CAP = 20


class MessageIn(In):
    kind: str = Field(pattern="^(observation|feedback|question)$")
    content: str = Field(min_length=1, max_length=2000)
    activity_id: int | None = None


class MessageOut(BaseModel):
    id: int
    kind: str
    content: str
    activity_title: str | None
    created_at: object
    seen_by_team: bool


@router.get("/family/children")
def my_children(p: Principal = Depends(require_roles("parent")), db: Session = Depends(get_db)):
    """The parent's own linked children. Available even when portal consent is withdrawn, so it can be switched back on."""
    rows = db.scalars(
        select(ChildProfile)
        .where(
            ChildProfile.organization_id == p.org_id,
            ChildProfile.id.in_(select(ParentChild.child_id).where(ParentChild.parent_id == p.id)),
        )
        .order_by(ChildProfile.id)
    ).all()
    out = []
    for c in rows:
        consents = latest_consents(db, c.id)
        history = db.scalars(
            select(ConsentRecord).where(ConsentRecord.child_id == c.id).order_by(ConsentRecord.id.desc()).limit(40)
        ).all()
        out.append(
            {
                "id": c.id,
                "display_name": c.display_name,
                "age_range": c.age_range,
                "consents": {
                    t: consents.get(t, "pending")
                    for t in ("data_processing", "parent_portal_access", "child_space_access", "ai_companion")
                },
                "consent_history": [
                    {"type": h.consent_type, "status": h.status, "at": h.withdrawn_at or h.granted_at or h.created_at}
                    for h in history
                ],
            }
        )
    return out


@router.get("/family/children/{child_id}/hub")
def hub(child_id: int, p: Principal = Depends(require_roles("parent")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)  # 404 for another family's child, 403 when portal consent is not granted
    plan = db.scalar(
        select(SupportPlan)
        .where(SupportPlan.child_id == child.id, SupportPlan.status.notin_(("draft", "archived")))
        .options(selectinload(SupportPlan.goals), selectinload(SupportPlan.activities).selectinload(Activity.goal))
        .order_by(SupportPlan.status.asc(), SupportPlan.id.desc())
    )
    allowed = family_goal_ids(db, child)
    specialists = db.scalars(
        select(User)
        .join(CaseAssignment, CaseAssignment.specialist_id == User.id)
        .where(CaseAssignment.child_id == child.id, CaseAssignment.is_active.is_(True))
        .order_by(User.full_name)
    ).all()
    stamps = []
    plan_out, goals_out, acts_out, done_out, counts = None, [], [], [], {"due_28": 0, "completed_28": 0, "overdue": 0}
    if plan:
        stamps.append(plan.updated_at)
        plan_out = {"title": plan.title, "description": plan.description, "status": plan.status, "review_date": plan.review_date}
        visible = [a for a in plan.activities if a.goal_id is None or a.goal_id in allowed]
        for g in plan.goals:
            if g.id not in allowed:
                continue
            stamps.append(g.updated_at)
            linked = [a for a in visible if a.goal_id == g.id and a.status != "cancelled"]
            goals_out.append(
                {
                    "id": g.id,
                    "title": g.title,
                    "description": g.description,
                    "expected_outcome": g.expected_outcome,
                    "status": g.status,
                    "review_date": g.review_date,
                    "activities_total": len(linked),
                    "activities_completed": sum(1 for a in linked if a.status == "completed"),
                }
            )
        t = utcnow().date()
        horizon = t - timedelta(days=27)
        for a in sorted(visible, key=lambda x: (x.due_date is None, x.due_date), reverse=True)[:100]:
            stamps.append(a.updated_at)
            acts_out.append(
                {
                    "id": a.id,
                    "title": a.title,
                    "goal_title": a.goal.title if a.goal else None,
                    "due_date": a.due_date,
                    "status": a.status,
                    "completed_at": a.completed_at,
                }
            )
        done_out = [x for x in acts_out if x["status"] == "completed" and x["completed_at"]]
        done_out.sort(key=lambda x: x["completed_at"], reverse=True)
        done_out = done_out[:30]
        for a in visible:
            if a.status == "cancelled":
                continue
            if a.due_date and horizon <= a.due_date <= t:
                counts["due_28"] += 1
                counts["completed_28"] += a.status == "completed"
            if a.due_date and a.due_date < t and a.status in ("pending", "in_progress"):
                counts["overdue"] += 1

    reports = db.scalars(
        select(Report)
        .where(Report.child_id == child.id, Report.status == "approved", Report.shared_with_family.is_(True))
        .options(selectinload(Report.approved_by))
        .order_by(Report.approved_at.desc())
    ).all()
    stamps += [r.shared_at for r in reports if r.shared_at]
    helps = db.scalars(
        select(HelpRequest)
        .where(HelpRequest.child_id == child.id, HelpRequest.target == "parent")
        .options(selectinload(HelpRequest.activity))
        .order_by(HelpRequest.id.desc())
        .limit(20)
    ).all()
    stamps += [h.created_at for h in helps]
    msgs = db.scalars(
        select(FamilyMessage)
        .where(FamilyMessage.child_id == child.id, FamilyMessage.parent_id == p.id)
        .options(selectinload(FamilyMessage.activity))
        .order_by(FamilyMessage.id.desc())
        .limit(30)
    ).all()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="family.hub.read",
        entity_type="child",
        entity_id=child.id,
        child_id=child.id,
    )
    db.commit()
    return {
        "child": {"id": child.id, "display_name": child.display_name, "age_range": child.age_range},
        "specialists": [s.full_name for s in specialists],
        "last_updated": max((s for s in stamps if s), default=None),
        "plan": plan_out,
        "goals": goals_out,
        "activities": acts_out,
        "completion_history": done_out,
        "activity_summary": counts,
        "reports": [
            {
                "id": r.id,
                "title": r.title,
                "period": {"from": r.period_from, "to": r.period_to},
                "approved_at": r.approved_at,
                "approved_by": r.approved_by.full_name if r.approved_by else None,
            }
            for r in reports
        ],
        "help_requests": [_help_out(h, child).model_dump() for h in helps],
        "messages": [_message_out(m).model_dump() for m in msgs],
        "data_processing_granted": consent_granted(db, child.id, "data_processing"),
    }


def _message_out(m: FamilyMessage) -> MessageOut:
    return MessageOut(
        id=m.id,
        kind=m.kind,
        content=m.content,
        activity_title=m.activity.title if m.activity else None,
        created_at=m.created_at,
        seen_by_team=m.read_at is not None,
    )


@router.get("/family/children/{child_id}/reports/{report_id}")
def family_report(child_id: int, report_id: int, p: Principal = Depends(require_roles("parent")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    r = db.get(Report, report_id)
    if r is None or r.child_id != child.id or r.status != "approved" or not r.shared_with_family or not r.family_content:
        raise HTTPException(status_code=404, detail="Report not found")
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="report.read",
        entity_type="report",
        entity_id=r.id,
        child_id=child.id,
        detail={"audience": "family"},
    )
    db.commit()
    return {"id": r.id, "shared_at": r.shared_at} | r.family_content


@router.post("/family/children/{child_id}/messages", status_code=201)
def send_message(child_id: int, data: MessageIn, p: Principal = Depends(require_roles("parent")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    if child.status == "closed":
        raise HTTPException(status_code=409, detail="This case is closed")
    if not consent_granted(db, child.id, "data_processing"):
        raise HTTPException(status_code=409, detail="Data-processing consent is needed before the team can receive messages")
    if data.activity_id is not None:
        act = db.get(Activity, data.activity_id)
        allowed = family_goal_ids(db, child)
        plan = db.get(SupportPlan, act.plan_id) if act else None
        if act is None or plan is None or plan.child_id != child.id or (act.goal_id is not None and act.goal_id not in allowed):
            raise HTTPException(status_code=404, detail="Activity not found")
    since = utcnow() - timedelta(days=1)
    n = db.scalar(
        select(func.count(FamilyMessage.id)).where(
            FamilyMessage.parent_id == p.id, FamilyMessage.child_id == child.id, FamilyMessage.created_at >= since
        )
    )
    if n >= DAILY_MESSAGE_CAP:
        raise HTTPException(status_code=429, detail="Daily message limit reached. Please try again tomorrow")
    m = FamilyMessage(child_id=child.id, parent_id=p.id, activity_id=data.activity_id, kind=data.kind, content=data.content)
    db.add(m)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="family.message.create",
        entity_type="family_message",
        entity_id=m.id,
        child_id=child.id,
        detail={"kind": data.kind},  # never the text
    )
    db.commit()
    return _message_out(
        db.scalars(select(FamilyMessage).where(FamilyMessage.id == m.id).options(selectinload(FamilyMessage.activity))).one()
    )


# ------------------------------------------------------------------ specialist side
@router.get("/children/{child_id}/family-messages")
def list_family_messages(
    child_id: int, p: Principal = Depends(require_roles("admin", "specialist")), db: Session = Depends(get_db)
):
    child = child_for(db, p, child_id)
    rows = db.scalars(
        select(FamilyMessage)
        .where(FamilyMessage.child_id == child.id)
        .options(selectinload(FamilyMessage.parent), selectinload(FamilyMessage.activity))
        .order_by(FamilyMessage.id.desc())
        .limit(50)
    ).all()
    if rows:  # reading a parent's words about a child is a sensitive read
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="family.message.read",
            entity_type="child",
            entity_id=child.id,
            child_id=child.id,
            detail={"count": len(rows)},
        )
        db.commit()
    return [
        {
            "id": m.id,
            "kind": m.kind,
            "content": m.content,
            "from": m.parent.full_name,
            "activity_title": m.activity.title if m.activity else None,
            "created_at": m.created_at,
            "read_at": m.read_at,
        }
        for m in rows
    ]


@router.post("/children/{child_id}/family-messages/{message_id}/read")
def mark_message_read(
    child_id: int, message_id: int, p: Principal = Depends(require_roles("specialist")), db: Session = Depends(get_db)
):
    child = child_for(db, p, child_id)
    m = db.get(FamilyMessage, message_id)
    if m is None or m.child_id != child.id:
        raise HTTPException(status_code=404, detail="Message not found")
    if m.read_at is None:
        m.read_at, m.read_by_id = utcnow(), p.id
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="family.message.seen",
            entity_type="family_message",
            entity_id=m.id,
            child_id=child.id,
        )
        db.commit()
    return {"id": m.id, "read_at": m.read_at}
