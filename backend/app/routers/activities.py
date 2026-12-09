from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import audit, progress
from app.access import (
    Principal,
    accessible_child_ids,
    child_for_clinical_write,
    consent_granted,
    get_principal,
    plan_for,
)
from app.db import get_db, utcnow
from app.models import (
    Activity,
    ActivityFeedback,
    CaseAssignment,
    Goal,
    ParentChild,
    SessionObservation,
    SupportPlan,
)
from app.schemas import (
    ActivityCreate,
    ActivityOut,
    ActivityStatus,
    ActivityUpdate,
    FeedbackIn,
    ObservationIn,
    ObservationOut,
)
from app.serializers import activity_out, today

router = APIRouter(tags=["activities"])


def _out(a: Activity, p: Principal) -> ActivityOut:
    return activity_out(a, a.plan.child.case_code, a.plan.child_id, p.role == "parent", today())


def _activity_for(db: Session, p: Principal, activity_id: int) -> Activity:
    a = db.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="Activity not found")
    plan_for(db, p, a.plan_id)
    if p.role == "parent" and a.goal is not None and not a.goal.approved_for_parent:
        raise HTTPException(status_code=404, detail="Activity not found")
    return a


def _validate_assignee_goal(db: Session, plan: SupportPlan, assignee_id: int | None, goal_id: int | None):
    if goal_id is not None:
        g = db.get(Goal, goal_id)
        if g is None or g.plan_id != plan.id:
            raise HTTPException(status_code=422, detail="Goal does not belong to this plan")
    if assignee_id is not None:
        is_spec = db.scalar(
            select(CaseAssignment.id).where(
                CaseAssignment.child_id == plan.child_id,
                CaseAssignment.specialist_id == assignee_id,
                CaseAssignment.is_active.is_(True),
            )
        )
        is_parent = db.scalar(
            select(ParentChild.id).where(ParentChild.child_id == plan.child_id, ParentChild.parent_id == assignee_id)
        )
        if not (is_spec or is_parent):
            raise HTTPException(status_code=422, detail="Assignee must be a specialist or parent on this case")


@router.get("/activities", response_model=list[ActivityOut])
def list_activities(
    child_id: int | None = None,
    plan_id: int | None = None,
    status: ActivityStatus | None = None,
    assignee_id: int | None = None,
    overdue: bool | None = None,
    p: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Activity)
        .join(SupportPlan, SupportPlan.id == Activity.plan_id)
        .where(SupportPlan.child_id.in_(accessible_child_ids(db, p)))
        .options(
            selectinload(Activity.plan).selectinload(SupportPlan.child),
            selectinload(Activity.assignee),
            selectinload(Activity.goal),
            selectinload(Activity.feedback).selectinload(ActivityFeedback.author),
        )
        .order_by(Activity.due_date.is_(None), Activity.due_date, Activity.id)
    )
    if p.role == "parent":
        stmt = stmt.where(SupportPlan.status.notin_(("draft", "archived")))
    if child_id:
        stmt = stmt.where(SupportPlan.child_id == child_id)
    if plan_id:
        stmt = stmt.where(Activity.plan_id == plan_id)
    if status:
        stmt = stmt.where(Activity.status == status)
    if assignee_id:
        stmt = stmt.where(Activity.assignee_id == assignee_id)
    rows = list(db.scalars(stmt))
    if p.role == "parent":
        rows = [a for a in rows if a.goal is None or a.goal.approved_for_parent]
    rows.sort(key=lambda a: a.status not in progress.OPEN_STATUSES)  # open items first (stable)
    if overdue is not None:
        t = today()
        rows = [a for a in rows if progress.is_overdue(a, t) == overdue]
    return [_out(a, p) for a in rows]


@router.post("/plans/{plan_id}/activities", response_model=ActivityOut, status_code=201)
def create_activity(plan_id: int, data: ActivityCreate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    plan = plan_for(db, p, plan_id)
    child_for_clinical_write(db, p, plan.child_id)
    _validate_assignee_goal(db, plan, data.assignee_id, data.goal_id)
    a = Activity(plan_id=plan.id, created_by_id=p.id, **data.model_dump())
    db.add(a)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="activity.create",
        entity_type="activity",
        entity_id=a.id,
        child_id=plan.child_id,
        detail={"assignee_id": a.assignee_id},
    )
    db.commit()
    db.refresh(a)
    return _out(a, p)


@router.get("/activities/{activity_id}", response_model=ActivityOut)
def get_activity(activity_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    return _out(_activity_for(db, p, activity_id), p)


@router.patch("/activities/{activity_id}", response_model=ActivityOut)
def update_activity(activity_id: int, data: ActivityUpdate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = _activity_for(db, p, activity_id)
    child_for_clinical_write(db, p, a.plan.child_id)
    fields = data.model_dump(exclude_unset=True)
    if fields.get("status") == "completed":
        raise HTTPException(status_code=422, detail="Use the complete action to complete an activity")
    _validate_assignee_goal(db, a.plan, fields.get("assignee_id"), fields.get("goal_id"))
    for k, v in fields.items():
        if k in ("title", "status") and v is None:
            continue
        setattr(a, k, v)
    if a.status != "completed":
        a.completed_at = None
        a.completed_by_id = None
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="activity.update",
        entity_type="activity",
        entity_id=a.id,
        child_id=a.plan.child_id,
        detail={"fields": sorted(fields)},
    )
    db.commit()
    db.refresh(a)
    return _out(a, p)


def _may_act(db: Session, p: Principal, a: Activity):
    """Parents may act only on activities assigned to them; specialists on their cases."""
    if p.role == "parent":
        if a.assignee_id != p.id:
            raise HTTPException(status_code=403, detail="This activity is not assigned to you")
    elif p.role == "specialist":
        child_for_clinical_write(db, p, a.plan.child_id)
        return
    else:
        raise HTTPException(status_code=403, detail="You do not have permission to do this")
    if not consent_granted(db, a.plan.child_id, "data_processing"):
        raise HTTPException(status_code=409, detail="Data-processing consent has not been granted for this case")
    if a.plan.status != "active":
        raise HTTPException(status_code=409, detail="The support plan is not active")


@router.post("/activities/{activity_id}/complete", response_model=ActivityOut)
def complete_activity(activity_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = _activity_for(db, p, activity_id)
    _may_act(db, p, a)
    if a.status == "cancelled":
        raise HTTPException(status_code=409, detail="A cancelled activity cannot be completed")
    if a.status != "completed":
        a.status = "completed"
        a.completed_at = utcnow()
        a.completed_by_id = p.id
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="activity.complete",
            entity_type="activity",
            entity_id=a.id,
            child_id=a.plan.child_id,
        )
        db.commit()
        db.refresh(a)
    return _out(a, p)


@router.post("/activities/{activity_id}/reopen", response_model=ActivityOut)
def reopen_activity(activity_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = _activity_for(db, p, activity_id)
    _may_act(db, p, a)
    if a.status == "completed":
        a.status = "pending"
        a.completed_at = None
        a.completed_by_id = None
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="activity.reopen",
            entity_type="activity",
            entity_id=a.id,
            child_id=a.plan.child_id,
        )
        db.commit()
        db.refresh(a)
    return _out(a, p)


@router.post("/activities/{activity_id}/feedback", response_model=ActivityOut, status_code=201)
def add_feedback(activity_id: int, data: FeedbackIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    a = _activity_for(db, p, activity_id)
    if p.role == "admin":
        raise HTTPException(status_code=403, detail="Only parents and specialists can leave feedback")
    if p.role == "specialist":
        child_for_clinical_write(db, p, a.plan.child_id)
    elif not consent_granted(db, a.plan.child_id, "data_processing"):
        raise HTTPException(status_code=409, detail="Data-processing consent has not been granted for this case")
    fb = ActivityFeedback(activity_id=a.id, author_id=p.id, content=data.content)
    db.add(fb)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="feedback.create",
        entity_type="activity",
        entity_id=a.id,
        child_id=a.plan.child_id,
    )
    db.commit()
    db.refresh(a)
    return _out(a, p)


# ---------------------------------------------------------- observations
def _obs_out(o: SessionObservation) -> ObservationOut:
    out = ObservationOut.model_validate(o)
    out.goal_title = o.goal.title if o.goal else None
    return out


@router.get("/observations", response_model=list[ObservationOut])
def list_observations(child_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    if p.role == "parent":
        raise HTTPException(status_code=403, detail="Session observations are not shared with parents")
    from app.access import child_for

    child = child_for(db, p, child_id)
    rows = db.scalars(
        select(SessionObservation)
        .where(SessionObservation.child_id == child.id)
        .options(selectinload(SessionObservation.goal), selectinload(SessionObservation.specialist))
        .order_by(SessionObservation.session_date.desc(), SessionObservation.id.desc())
    )
    result = [_obs_out(o) for o in rows]
    # Observations are the most sensitive free text in the system: reading them is audited.
    audit.record(db, org_id=p.org_id, actor_id=p.id, action="observation.view", entity_type="observation", child_id=child.id)
    db.commit()
    return result


@router.post("/plans/{plan_id}/observations", response_model=ObservationOut, status_code=201)
def create_observation(plan_id: int, data: ObservationIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    plan = plan_for(db, p, plan_id)
    child_for_clinical_write(db, p, plan.child_id)
    if data.session_date > today():
        raise HTTPException(status_code=422, detail="Session date cannot be in the future")
    if data.goal_id is not None:
        g = db.get(Goal, data.goal_id)
        if g is None or g.plan_id != plan.id:
            raise HTTPException(status_code=422, detail="Goal does not belong to this plan")
    o = SessionObservation(plan_id=plan.id, child_id=plan.child_id, specialist_id=p.id, **data.model_dump())
    db.add(o)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="observation.create",
        entity_type="observation",
        entity_id=o.id,
        child_id=plan.child_id,
    )
    db.commit()
    db.refresh(o)
    return _obs_out(o)
