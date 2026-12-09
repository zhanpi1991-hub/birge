"""Deterministic, transparent progress logic.

Three separate signals are kept apart on purpose:
  1. task completion       -> Activity.status (what people did)
  2. milestone achievement -> Goal.status / GoalMilestone (what a specialist documented)
  3. qualitative notes     -> SessionObservation / ActivityFeedback (free text)

Completing activities NEVER changes a goal's status.
"""

from collections import defaultdict
from datetime import date, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.i18n import tr
from app.models import (
    Activity,
    ActivityFeedback,
    ChildProfile,
    Goal,
    GoalMilestone,
    SessionObservation,
    SupportPlan,
)

OPEN_STATUSES = ("pending", "in_progress")
CLOSED_GOAL_STATUSES = ("milestone_reached", "discontinued")
REVIEW_WINDOW_DAYS = 14
ALMATY = timezone(timedelta(hours=5))  # Kazakhstan calendar used for "today" and week buckets


PROGRESS_NOTICE = (
    "Task completion shows what has been done. Milestone status reflects only what a "
    "specialist has documented. Neither is a clinical assessment."
)


def is_overdue(a: Activity, today: date) -> bool:
    return a.status in OPEN_STATUSES and a.due_date is not None and a.due_date < today


def task_stats(activities: list[Activity], today: date) -> dict:
    counted = [a for a in activities if a.status != "cancelled"]
    completed = sum(1 for a in counted if a.status == "completed")
    overdue = sum(1 for a in counted if is_overdue(a, today))
    total = len(counted)
    return {
        "total": total,
        "completed": completed,
        "pending": sum(1 for a in counted if a.status in OPEN_STATUSES),
        "overdue": overdue,
        "completion_rate": round(completed / total, 4) if total else None,
    }


def goal_review_reason(g: Goal, today: date, lang: str = "en") -> str | None:
    if g.status in CLOSED_GOAL_STATUSES:
        return None
    if g.status == "needs_review":
        return tr(lang, "Flagged for review by specialist")
    if g.review_date and g.review_date <= today:
        return tr(lang, "Review date reached")
    return None


def plan_review_due(p: SupportPlan, today: date) -> bool:
    return p.status == "active" and p.review_date is not None and p.review_date <= today + timedelta(days=REVIEW_WINDOW_DAYS)


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def child_progress(db: Session, child: ChildProfile, today: date, audience: str = "staff", lang: str = "en") -> dict:
    parent_view = audience == "parent"
    plan_stmt = (
        select(SupportPlan)
        .where(SupportPlan.child_id == child.id, SupportPlan.status != "archived")
        .options(
            selectinload(SupportPlan.goals).selectinload(Goal.milestones).selectinload(GoalMilestone.recorded_by),
            selectinload(SupportPlan.activities).selectinload(Activity.feedback),
        )
    )
    if parent_view:
        plan_stmt = plan_stmt.where(SupportPlan.status != "draft")
    plans = list(db.scalars(plan_stmt))
    goals = [g for p in plans for g in p.goals if (g.approved_for_parent or not parent_view)]
    visible_goal_ids = {g.id for g in goals}
    activities = [a for p in plans for a in p.activities if not parent_view or a.goal_id is None or a.goal_id in visible_goal_ids]

    by_status: dict[str, int] = defaultdict(int)
    for g in goals:
        by_status[g.status] += 1

    needs_review = []
    for g in goals:
        reason = goal_review_reason(g, today)
        if reason:
            needs_review.append({"goal_id": g.id, "title": g.title, "review_date": g.review_date, "reason": reason})

    milestones = sorted((m for g in goals for m in g.milestones), key=lambda m: m.recorded_at, reverse=True)
    history = [
        {
            "goal_id": m.goal_id,
            "goal_title": next(g.title for g in goals if g.id == m.goal_id),
            "status": m.status,
            "note": m.note,
            "recorded_at": m.recorded_at,
            "recorded_by": m.recorded_by.full_name,
        }
        for m in milestones
    ]

    # Weekly completion counts for the last 8 weeks (real completion timestamps only).
    this_week = _week_start(today)
    weeks = [this_week - timedelta(weeks=i) for i in range(7, -1, -1)]
    counts = {w: 0 for w in weeks}
    for a in activities:
        if a.status == "completed" and a.completed_at:
            w = _week_start(a.completed_at.astimezone(ALMATY).date())
            if w in counts:
                counts[w] += 1
    weekly = [{"week_start": w, "completed": counts[w]} for w in weeks]

    events: list[dict] = []
    for m in milestones[:10]:
        events.append(
            {
                "type": "milestone",
                "at": m.recorded_at,
                "text": tr(lang, "Milestone documented: {title}", title=next(g.title for g in goals if g.id == m.goal_id)),
            }
        )
    for a in activities:
        if a.status == "completed" and a.completed_at:
            events.append(
                {
                    "type": "activity_completed",
                    "at": a.completed_at,
                    "text": tr(lang, "Activity completed: {title}", title=a.title),
                }
            )
        for f in a.feedback:
            events.append(
                {
                    "type": "feedback",
                    "at": f.created_at,
                    "text": tr(lang, "Feedback from {name} on: {title}", name=f.author.full_name, title=a.title),
                }
            )
    obs_count = None
    if not parent_view:
        obs = list(
            db.scalars(
                select(SessionObservation)
                .where(SessionObservation.child_id == child.id)
                .order_by(SessionObservation.session_date.desc(), SessionObservation.id.desc())
            )
        )
        obs_count = len(obs)
        for o in obs[:5]:
            events.append(
                {
                    "type": "observation",
                    "at": o.created_at,
                    "text": tr(lang, "Session observation recorded ({date})", date=o.session_date.isoformat()),
                }
            )
    events.sort(key=lambda e: e["at"], reverse=True)

    return {
        "child_id": child.id,
        "as_of": today,
        "tasks": task_stats(activities, today),
        "goals": {
            "total": len(goals),
            "by_status": dict(by_status),
            "milestones_reached": by_status.get("milestone_reached", 0),
            "needs_review": needs_review,
        },
        "milestone_history": history,
        "weekly_completions": weekly,
        "observation_count": obs_count,
        "recent_changes": events[:10],
        "notice": tr(lang, PROGRESS_NOTICE),
    }


def dashboard(db: Session, child_ids: list[int], specialist_count: int, today: date, lang: str = "en") -> dict:
    children = list(db.scalars(select(ChildProfile).where(ChildProfile.id.in_(child_ids)))) if child_ids else []
    active_ids = [c.id for c in children if c.status == "active"]
    plans = (
        list(
            db.scalars(
                select(SupportPlan)
                .where(SupportPlan.child_id.in_(child_ids))
                .options(selectinload(SupportPlan.goals), selectinload(SupportPlan.activities))
            )
        )
        if child_ids
        else []
    )
    active_plans = [p for p in plans if p.status == "active"]
    acts = [a for p in active_plans for a in p.activities if a.status != "cancelled"]
    stats = task_stats(acts, today)
    child_by_id = {c.id: c for c in children}

    review: dict[int, dict] = {}
    for p in active_plans:
        reasons = []
        if plan_review_due(p, today):
            reasons.append(
                tr(
                    lang,
                    "Plan review overdue {date}" if p.review_date < today else "Plan review due {date}",
                    date=p.review_date.isoformat(),
                )
            )
        for g in p.goals:
            r = goal_review_reason(g, today, lang)
            if r:
                reasons.append(tr(lang, "Goal '{title}': {reason}", title=g.title, reason=r))
        if reasons and p.child_id in child_by_id:
            c = child_by_id[p.child_id]
            entry = review.setdefault(
                c.id, {"child_id": c.id, "case_code": c.case_code, "display_name": c.display_name, "reasons": []}
            )
            entry["reasons"].extend(reasons)

    recent: list[dict] = []
    if child_ids:
        for m in db.scalars(
            select(GoalMilestone)
            .join(Goal)
            .join(SupportPlan)
            .where(SupportPlan.child_id.in_(child_ids))
            .options(selectinload(GoalMilestone.goal).selectinload(Goal.plan))
            .order_by(GoalMilestone.recorded_at.desc())
            .limit(8)
        ):
            recent.append(
                {
                    "type": "milestone",
                    "at": m.recorded_at,
                    "case_code": child_by_id[m.goal.plan.child_id].case_code,
                    "text": tr(lang, "Milestone documented for '{title}'", title=m.goal.title),
                }
            )
        for a in db.scalars(
            select(Activity)
            .join(SupportPlan)
            .where(SupportPlan.child_id.in_(child_ids), Activity.status == "completed")
            .options(selectinload(Activity.plan))
            .order_by(Activity.completed_at.desc())
            .limit(8)
        ):
            recent.append(
                {
                    "type": "activity_completed",
                    "at": a.completed_at,
                    "case_code": child_by_id[a.plan.child_id].case_code,
                    "text": tr(lang, "Activity completed: {title}", title=a.title),
                }
            )
        for f in db.scalars(
            select(ActivityFeedback)
            .join(Activity)
            .join(SupportPlan)
            .where(SupportPlan.child_id.in_(child_ids))
            .options(selectinload(ActivityFeedback.author), selectinload(ActivityFeedback.activity).selectinload(Activity.plan))
            .order_by(ActivityFeedback.created_at.desc())
            .limit(8)
        ):
            recent.append(
                {
                    "type": "feedback",
                    "at": f.created_at,
                    "case_code": child_by_id[f.activity.plan.child_id].case_code,
                    "text": tr(lang, "Feedback from {name}: {title}", name=f.author.full_name, title=f.activity.title),
                }
            )
        for o in db.scalars(
            select(SessionObservation)
            .where(SessionObservation.child_id.in_(child_ids))
            .order_by(SessionObservation.created_at.desc())
            .limit(8)
        ):
            recent.append(
                {
                    "type": "observation",
                    "at": o.created_at,
                    "case_code": child_by_id[o.child_id].case_code,
                    "text": tr(lang, "Session observation recorded ({date})", date=o.session_date.isoformat()),
                }
            )
    recent.sort(key=lambda e: e["at"], reverse=True)

    return {
        "as_of": today,
        "active_cases": len(active_ids),
        "active_specialists": specialist_count,
        "active_plans": len(active_plans),
        "pending_activities": stats["pending"],
        "overdue_activities": stats["overdue"],
        "completion_rate": stats["completion_rate"],
        "cases_requiring_review": list(review.values()),
        "recent_activity": recent[:10],
    }
