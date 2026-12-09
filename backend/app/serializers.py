from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import progress
from app.access import Principal
from app.models import (
    Activity,
    CaseAssignment,
    ChildProfile,
    ConsentRecord,
    Goal,
    ParentChild,
    SupportPlan,
    User,
)
from app.schemas import (
    ActivityCounts,
    ActivityOut,
    ChildOut,
    FeedbackOut,
    GoalOut,
    MilestoneOut,
    PlanBrief,
    PlanOut,
    UserBrief,
)

ALMATY = timezone(timedelta(hours=5))  # Kazakhstan: UTC+5


def today() -> date:
    return datetime.now(UTC).astimezone(ALMATY).date()


def brief(u: User | None) -> UserBrief | None:
    return UserBrief.model_validate(u) if u else None


def activity_out(a: Activity, child_code: str, child_id: int, parent_view: bool, t: date) -> ActivityOut:
    goal = a.goal
    hide_goal = parent_view and goal is not None and not goal.approved_for_parent
    return ActivityOut(
        id=a.id,
        plan_id=a.plan_id,
        child_id=child_id,
        child_code=child_code,
        goal_id=None if hide_goal else a.goal_id,
        goal_title=None if (goal is None or hide_goal) else goal.title,
        title=a.title,
        instructions=a.instructions,
        assignee=brief(a.assignee),
        due_date=a.due_date,
        status=a.status,
        is_overdue=progress.is_overdue(a, t),
        created_at=a.created_at,
        completed_at=a.completed_at,
        child_visible=a.child_visible,
        steps=a.steps,
        icon=a.icon,
        time_of_day=a.time_of_day,
        translations=a.translations,
        feedback=[FeedbackOut.model_validate(f) for f in a.feedback],
    )


def goal_out(g: Goal) -> GoalOut:
    acts = [a for a in g.activities if a.status != "cancelled"]
    out = GoalOut.model_validate(g)
    out.milestones = [MilestoneOut.model_validate(m) for m in g.milestones]
    out.activity_counts = ActivityCounts(total=len(acts), completed=sum(1 for a in acts if a.status == "completed"))
    return out


def plan_out(plan: SupportPlan, p: Principal) -> PlanOut:
    t = today()
    parent_view = p.role == "parent"
    goals = [g for g in plan.goals if g.approved_for_parent or not parent_view]
    return PlanOut(
        id=plan.id,
        child_id=plan.child_id,
        child_code=plan.child.case_code,
        title=plan.title,
        description=plan.description,
        status=plan.status,
        review_date=plan.review_date,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        specialists=[UserBrief.model_validate(l.specialist) for l in plan.specialist_links],
        goals=[goal_out(g) for g in goals],
        activities=[activity_out(a, plan.child.case_code, plan.child_id, parent_view, t) for a in plan.activities],
    )


def latest_consents(db: Session, child_id: int) -> dict[str, str]:
    out: dict[str, str] = {}
    for c in db.scalars(select(ConsentRecord).where(ConsentRecord.child_id == child_id).order_by(ConsentRecord.id)):
        out[c.consent_type] = c.status
    return out


def child_out(db: Session, c: ChildProfile, p: Principal) -> ChildOut:
    specs = db.scalars(
        select(User)
        .join(CaseAssignment, CaseAssignment.specialist_id == User.id)
        .where(CaseAssignment.child_id == c.id, CaseAssignment.is_active.is_(True))
    ).all()
    parents = db.scalars(
        select(User).join(ParentChild, ParentChild.parent_id == User.id).where(ParentChild.child_id == c.id)
    ).all()
    plan_stmt = select(SupportPlan).where(SupportPlan.child_id == c.id, SupportPlan.status == "active")
    plan = db.scalars(plan_stmt.order_by(SupportPlan.id.desc())).first()
    if plan is None and p.role != "parent":
        plan = db.scalars(
            select(SupportPlan)
            .where(SupportPlan.child_id == c.id, SupportPlan.status.in_(("draft", "on_hold")))
            .order_by(SupportPlan.id.desc())
        ).first()
    if p.role == "parent":
        parents = [u for u in parents if u.id == p.id]  # parents see only themselves
    return ChildOut(
        id=c.id,
        case_code=c.case_code,
        display_name=c.display_name,
        age_range=c.age_range,
        status=c.status,
        admin_notes=c.admin_notes if p.role == "admin" else None,
        specialists=[UserBrief.model_validate(u) for u in specs],
        parents=[UserBrief.model_validate(u) for u in parents],
        active_plan=PlanBrief.model_validate(plan) if plan else None,
        consents=latest_consents(db, c.id),
        created_at=c.created_at,
    )
