from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas import In, Out

Feeling = Literal["happy", "calm", "tired", "worried", "upset"]
HelpTarget = Literal["parent", "specialist"]


class CheckinIn(In):
    feeling: Feeling


class HelpIn(In):
    target: HelpTarget
    activity_id: int | None = None


class TaskItem(BaseModel):
    id: int
    title: str
    icon: str | None
    time_of_day: str | None
    status: str
    done: bool
    carried_over: bool  # was planned for an earlier day and is still waiting (never shown as "overdue" to a child)
    step_count: int


class TaskDetail(TaskItem):
    steps: list[str]
    instructions: str | None


class Reminder(BaseModel):
    kind: Literal["now", "later", "waiting"]
    task_id: int
    title: str
    time_of_day: str | None


class HelpOut(Out):
    id: int
    target: HelpTarget
    status: Literal["open", "acknowledged", "resolved"]
    created_at: datetime


class Badge(BaseModel):
    key: str
    earned: bool
    threshold: int
    value: int


class Achievements(BaseModel):
    completed_total: int
    completed_today: int
    streak_days: int
    badges: list[Badge]


class ChildHome(BaseModel):
    as_of: date
    display_name: str
    language: str
    schedule: list[TaskItem]
    later_count: int
    reminders: list[Reminder]
    checkin_today: Feeling | None
    open_help: list[HelpOut]
    achievements: Achievements
    milo_enabled: bool


class MiloTurn(In):
    role: Literal["user", "milo"]
    text: str = Field(max_length=400)


class MiloIn(In):
    intent: Literal["what_now", "schedule", "steps", "explain", "choose", "encourage", "help"] | None = None
    message: str | None = Field(default=None, max_length=200)
    task_id: int | None = Field(default=None, ge=1, le=2_147_483_647)
    # Earlier turns of this one conversation, kept only in the browser and sent back for context. Never stored.
    history: list[MiloTurn] = Field(default_factory=list, max_length=6)


class MiloOut(BaseModel):
    intent: str
    text: str
    action: Literal["open_task", "offer_help"] | None = None
    task_id: int | None = None
    safety: bool = False
    disclosure: str
    # "ai": written by a language model; "rules": built-in keyword/template answer; "safety": fixed safety reply.
    source: Literal["ai", "rules", "safety"] = "rules"
    ai_available: bool = False


class MiloInfo(BaseModel):
    enabled: bool
    disclosure: str
    ai_available: bool = False
