from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.access import (
    Principal,
    accessible_child_ids,
    child_for_clinical_write,
    get_principal,
    plan_for,
)
from app.db import get_db
from app.models import (
    CaseAssignment,
    Goal,
    GoalMilestone,
    PlanSpecialist,
    SupportPlan,
    User,
)
from app.schemas import (
    GoalCreate,
    GoalOut,
    GoalUpdate,
    MilestoneIn,
    PlanCreate,
    PlanOut,
    PlanStatus,
    PlanUpdate,
)
from app.serializers import goal_out, plan_out

router = APIRouter(tags=["plans"])

_PLAN_LOAD = (
    selectinload(SupportPlan.child),
    selectinload(SupportPlan.specialist_links).selectinload(PlanSpecialist.specialist),
    selectinload(SupportPlan.goals).selectinload(Goal.milestones).selectinload(GoalMilestone.recorded_by),
    selectinload(SupportPlan.goals).selectinload(Goal.activities),
)


def _case_specialists(db: Session, child_id: int, ids: list[int]) -> list[User]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    users = db.scalars(
        select(User)
        .join(CaseAssignment, CaseAssignment.specialist_id == User.id)
        .where(CaseAssignment.child_id == child_id, CaseAssignment.is_active.is_(True), User.id.in_(ids))
    ).all()
    if len(users) != len(ids):
        raise HTTPException(status_code=422, detail="Plan specialists must be assigned to this case")
    return list(users)


def _set_plan_specialists(db: Session, plan: SupportPlan, users: list[User]):
    wanted = {u.id for u in users}
    for link in list(plan.specialist_links):
        if link.specialist_id not in wanted:
            plan.specialist_links.remove(link)
    have = {l.specialist_id for l in plan.specialist_links}
    for uid in wanted - have:
        plan.specialist_links.append(PlanSpecialist(specialist_id=uid))


def _ensure_single_active(db: Session, child_id: int, exclude_plan_id: int | None = None):
    """Friendly pre-check; the unique index uq_one_active_plan_per_child is the real guarantee."""
    other = db.scalar(
        select(SupportPlan.id).where(
            SupportPlan.child_id == child_id, SupportPlan.status == "active", SupportPlan.id != (exclude_plan_id or 0)
        )
    )
    if other:
        raise HTTPException(status_code=409, detail="This case already has an active support plan")


def _reload(db: Session, plan_id: int) -> SupportPlan:
    return db.scalars(
        select(SupportPlan).where(SupportPlan.id == plan_id).options(*_PLAN_LOAD, selectinload(SupportPlan.activities))
    ).one()


@router.get("/plans", response_model=list[PlanOut])
def list_plans(
    child_id: int | None = None,
    status: PlanStatus | None = None,
    p: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
):
    stmt = (
        select(SupportPlan)
        .where(SupportPlan.child_id.in_(accessible_child_ids(db, p)))
        .options(*_PLAN_LOAD, selectinload(SupportPlan.activities))
        .order_by(SupportPlan.id.desc())
    )
    if child_id:
        stmt = stmt.where(SupportPlan.child_id == child_id)
    if status:
        stmt = stmt.where(SupportPlan.status == status)
    if p.role == "parent":
        stmt = stmt.where(SupportPlan.status.notin_(("draft", "archived")))
    return [plan_out(pl, p) for pl in db.scalars(stmt)]


@router.post("/children/{child_id}/plans", response_model=PlanOut, status_code=201)
def create_plan(child_id: int, data: PlanCreate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    child = child_for_clinical_write(db, p, child_id)
    specialists = _case_specialists(db, child.id, data.specialist_ids or [p.id])
    if data.status == "active":
        _ensure_single_active(db, child.id)
    plan = SupportPlan(
        organization_id=p.org_id,
        child_id=child.id,
        title=data.title,
        description=data.description,
        review_date=data.review_date,
        status=data.status,
        created_by_id=p.id,
    )
    db.add(plan)
    db.flush()
    _set_plan_specialists(db, plan, specialists)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="plan.create",
        entity_type="plan",
        entity_id=plan.id,
        child_id=child.id,
        detail={"status": plan.status},
    )
    db.commit()
    return plan_out(_reload(db, plan.id), p)


@router.get("/plans/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    plan = plan_for(db, p, plan_id)
    return plan_out(_reload(db, plan.id), p)


@router.patch("/plans/{plan_id}", response_model=PlanOut)
def update_plan(plan_id: int, data: PlanUpdate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    plan = plan_for(db, p, plan_id)
    child_for_clinical_write(db, p, plan.child_id)
    fields = data.model_dump(exclude_unset=True)
    spec_ids = fields.pop("specialist_ids", None)
    old_status = plan.status
    for k, v in fields.items():
        if k in ("title", "status") and v is None:
            continue
        setattr(plan, k, v)
    if plan.status == "active":
        _ensure_single_active(db, plan.child_id, plan.id)
    if spec_ids is not None:
        _set_plan_specialists(db, plan, _case_specialists(db, plan.child_id, spec_ids))
    action = "plan.status_change" if plan.status != old_status else "plan.update"
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action=action,
        entity_type="plan",
        entity_id=plan.id,
        child_id=plan.child_id,
        detail={"from": old_status, "to": plan.status}
        if action == "plan.status_change"
        else {"fields": sorted(data.model_dump(exclude_unset=True))},
    )
    db.commit()
    return plan_out(_reload(db, plan.id), p)


# ---------------------------------------------------------------- goals
def _goal_for(db: Session, p: Principal, goal_id: int) -> Goal:
    g = db.get(Goal, goal_id)
    if g is None:
        raise HTTPException(status_code=404, detail="Goal not found")
    plan_for(db, p, g.plan_id)  # enforces org / case / parent visibility
    if p.role == "parent" and not g.approved_for_parent:
        raise HTTPException(status_code=404, detail="Goal not found")
    return g


@router.post("/plans/{plan_id}/goals", response_model=GoalOut, status_code=201)
def create_goal(plan_id: int, data: GoalCreate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    plan = plan_for(db, p, plan_id)
    child_for_clinical_write(db, p, plan.child_id)
    g = Goal(plan_id=plan.id, **data.model_dump())
    db.add(g)
    db.flush()
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="goal.create", entity_type="goal", entity_id=g.id, child_id=plan.child_id
    )
    db.commit()
    return goal_out(g)


@router.get("/goals/{goal_id}", response_model=GoalOut)
def get_goal(goal_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    return goal_out(_goal_for(db, p, goal_id))


@router.patch("/goals/{goal_id}", response_model=GoalOut)
def update_goal(goal_id: int, data: GoalUpdate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    g = _goal_for(db, p, goal_id)
    child_for_clinical_write(db, p, g.plan.child_id)
    fields = data.model_dump(exclude_unset=True)
    for k, v in fields.items():
        if k in ("title", "approved_for_parent") and v is None:
            continue
        setattr(g, k, v)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="goal.update",
        entity_type="goal",
        entity_id=g.id,
        child_id=g.plan.child_id,
        detail={"fields": sorted(fields)},
    )
    db.commit()
    return goal_out(g)


@router.post("/goals/{goal_id}/milestones", response_model=GoalOut, status_code=201)
def document_milestone(goal_id: int, data: MilestoneIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """The only way a goal's status changes: a specialist documents it explicitly."""
    g = _goal_for(db, p, goal_id)
    child_for_clinical_write(db, p, g.plan.child_id)
    old = g.status
    g.milestones.append(GoalMilestone(status=data.status, note=data.note, recorded_by_id=p.id))
    g.status = data.status
    if data.next_review_date is not None:
        g.review_date = data.next_review_date
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="goal.milestone",
        entity_type="goal",
        entity_id=g.id,
        child_id=g.plan.child_id,
        detail={"from": old, "to": data.status},
    )
    db.commit()
    db.refresh(g)
    return goal_out(g)
