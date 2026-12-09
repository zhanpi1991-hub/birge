"""Child Space logic: what a child may see, derived only from approved (child_visible) activities."""

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import progress
from app.models import Activity, FeelingCheckin, SupportPlan
from app.schemas_child import Achievements, Badge, Reminder, TaskDetail, TaskItem

SLOTS = ("morning", "afternoon", "evening")
BADGES = (
    ("first_task", "total", 1),
    ("five_tasks", "total", 5),
    ("ten_tasks", "total", 10),
    ("streak_3", "streak", 3),
    ("streak_7", "streak", 7),
)


def visible_activities(db: Session, child_id: int) -> list[Activity]:
    return list(
        db.scalars(
            select(Activity)
            .join(SupportPlan, SupportPlan.id == Activity.plan_id)
            .where(
                SupportPlan.child_id == child_id,
                SupportPlan.status == "active",
                Activity.child_visible.is_(True),
                Activity.status != "cancelled",
            )
            .order_by(Activity.id)
        )
    )


def local_day(dt: datetime) -> date:
    return dt.astimezone(progress.ALMATY).date()


def current_slot(now: datetime) -> str:
    h = now.astimezone(progress.ALMATY).hour
    return "morning" if h < 12 else "afternoon" if h < 17 else "evening"


def localized(a: Activity, lang: str) -> dict:
    """Title/steps/instructions in the child's language when a translation exists, else the original."""
    tr = (a.translations or {}).get(lang) if lang != "en" else None
    tr = tr or {}
    return {
        "title": tr.get("title") or a.title,
        "steps": tr.get("steps") or a.steps or [],
        "instructions": tr.get("instructions") or a.instructions,
    }


def task_item(a: Activity, t: date, lang: str = "en") -> TaskItem:
    return TaskItem(
        id=a.id,
        title=localized(a, lang)["title"],
        icon=a.icon,
        time_of_day=a.time_of_day,
        status=a.status,
        done=a.status == "completed",
        carried_over=a.status != "completed" and a.due_date is not None and a.due_date < t,
        step_count=len(localized(a, lang)["steps"]),
    )


def task_detail(a: Activity, t: date, lang: str = "en") -> TaskDetail:
    loc = localized(a, lang)
    steps = list(loc["steps"])
    if not steps and loc["instructions"]:
        steps = [loc["instructions"]]
    return TaskDetail(**task_item(a, t, lang).model_dump(), steps=steps, instructions=loc["instructions"])


def _slot_key(a: Activity) -> int:
    return SLOTS.index(a.time_of_day) if a.time_of_day in SLOTS else len(SLOTS)


def todays_schedule(acts: list[Activity], t: date) -> tuple[list[Activity], int]:
    """Open tasks planned for today (or the last 3 days), tasks finished today, and the count of later tasks."""
    shown = []
    later = 0
    for a in acts:
        if a.status == "completed":
            if a.completed_at is not None and local_day(a.completed_at) == t:
                shown.append(a)
        elif a.due_date is None or t - timedelta(days=3) <= a.due_date <= t:
            shown.append(a)  # older open items stay visible to adults but are not piled onto a child
        else:
            later += 1
    shown.sort(key=lambda a: (a.status == "completed", _slot_key(a), a.id))
    return shown, later


def reminders(shown: list[Activity], now: datetime, lang: str = "en") -> list[Reminder]:
    slot = current_slot(now)
    out: list[Reminder] = []
    for a in shown:
        if a.status == "completed":
            continue
        if a.time_of_day is None or SLOTS.index(a.time_of_day) <= SLOTS.index(slot):
            kind = "now"
        else:
            kind = "later"
        if a.due_date is not None and a.due_date < now.astimezone(progress.ALMATY).date():
            kind = "waiting"
        out.append(Reminder(kind=kind, task_id=a.id, title=localized(a, lang)["title"], time_of_day=a.time_of_day))
    order = {"now": 0, "waiting": 1, "later": 2}
    out.sort(key=lambda r: order[r.kind])
    return out[:3]


def achievements(acts: list[Activity], t: date) -> Achievements:
    done = [a for a in acts if a.status == "completed" and a.completed_at is not None]
    days = {local_day(a.completed_at) for a in done}
    streak = 0
    day = t if t in days else t - timedelta(days=1)
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    total = len(done)
    values = {"total": total, "streak": streak}
    return Achievements(
        completed_total=total,
        completed_today=sum(1 for a in done if local_day(a.completed_at) == t),
        streak_days=streak,
        badges=[Badge(key=k, earned=values[src] >= n, threshold=n, value=min(values[src], n)) for k, src, n in BADGES],
    )


def checkin_today(db: Session, child_id: int, t: date) -> str | None:
    rows = db.scalars(
        select(FeelingCheckin).where(FeelingCheckin.child_id == child_id).order_by(FeelingCheckin.id.desc()).limit(5)
    )
    for r in rows:
        if local_day(r.created_at) == t:
            return r.feeling
    return None
