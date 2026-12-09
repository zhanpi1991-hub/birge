import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["admin", "specialist", "parent", "child"]
Language = Literal["en", "ru", "kk"]
Icon = Literal["sun", "moon", "food", "brush", "book", "walk", "play", "home", "music", "hand", "star", "bag"]
TimeOfDay = Literal["morning", "afternoon", "evening"]
ChildStatus = Literal["active", "paused", "closed"]
PlanStatus = Literal["draft", "active", "on_hold", "completed", "archived"]
GoalStatus = Literal["not_started", "in_progress", "milestone_reached", "needs_review", "discontinued"]
ActivityStatus = Literal["pending", "in_progress", "completed", "cancelled"]
ConsentType = Literal["data_processing", "parent_portal_access", "child_space_access", "ai_companion"]
ConsentStatus = Literal["pending", "granted", "withdrawn"]


# Identifiers submitted by clients: positive and within a 32-bit database integer, so an absurd value
# is a clean 422 rather than a driver overflow. Id lists are capped to keep requests bounded.
Id = Annotated[int, Field(ge=1, le=2_147_483_647)]
IdArray = Annotated[list[Id], Field(max_length=100)]

# NUL and other C0 control characters (tab, newline and carriage return stay allowed in free text).
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("*", mode="after")
    @classmethod
    def _no_control_characters(cls, v):
        items = v if isinstance(v, list) else [v]
        if any(isinstance(x, str) and _CONTROL.search(x) for x in items):
            raise ValueError("Control characters are not allowed")
        return v


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth / users
class LoginIn(In):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class OrgOut(Out):
    id: int
    name: str


class UserBrief(Out):
    id: int
    full_name: str
    email: str


class UserOut(UserBrief):
    role: Role
    is_active: bool


class MeOut(BaseModel):
    user: UserBrief
    role: Role
    organization: OrgOut
    language: Language = "en"


class LanguageIn(In):
    language: Language


class UserCreate(In):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    role: Literal["specialist", "parent"]
    password: str = Field(min_length=10, max_length=200)


class UserUpdate(In):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=200)


# ---- children
class ChildCreate(In):
    case_code: str = Field(min_length=1, max_length=40)
    display_name: str = Field(min_length=1, max_length=120)
    age_range: str | None = Field(default=None, max_length=20)
    admin_notes: str | None = Field(default=None, max_length=2000)
    specialist_ids: IdArray = []
    parent_ids: IdArray = []


class ChildUpdate(In):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    age_range: str | None = Field(default=None, max_length=20)
    status: ChildStatus | None = None
    admin_notes: str | None = Field(default=None, max_length=2000)


class IdList(In):
    ids: IdArray


class ConsentIn(In):
    consent_type: ConsentType
    status: Literal["granted", "withdrawn"]
    note: str | None = Field(default=None, max_length=500)


class ConsentOut(Out):
    id: int
    child_id: int
    consent_type: ConsentType
    status: ConsentStatus
    granted_at: datetime | None
    withdrawn_at: datetime | None
    created_at: datetime
    note: str | None
    parent: UserBrief | None = None
    recorded_by: UserBrief | None = None


class ChildOut(BaseModel):
    id: int
    case_code: str
    display_name: str
    age_range: str | None
    status: ChildStatus
    admin_notes: str | None = None
    specialists: list[UserBrief]
    parents: list[UserBrief]
    active_plan: "PlanBrief | None" = None
    consents: dict[str, str]  # consent_type -> latest status
    created_at: datetime


# ---- plans / goals / activities
class PlanBrief(Out):
    id: int
    title: str
    status: PlanStatus
    review_date: date | None


class PlanCreate(In):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    review_date: date | None = None
    status: Literal["draft", "active"] = "draft"
    specialist_ids: IdArray = []


class PlanUpdate(In):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    review_date: date | None = None
    status: PlanStatus | None = None
    specialist_ids: IdArray | None = None


class GoalCreate(In):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    expected_outcome: str | None = Field(default=None, max_length=4000)
    baseline: str | None = Field(default=None, max_length=4000)
    target_milestone: str | None = Field(default=None, max_length=4000)
    review_date: date | None = None
    approved_for_parent: bool = False


class GoalUpdate(In):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    expected_outcome: str | None = Field(default=None, max_length=4000)
    baseline: str | None = Field(default=None, max_length=4000)
    target_milestone: str | None = Field(default=None, max_length=4000)
    review_date: date | None = None
    approved_for_parent: bool | None = None


class MilestoneIn(In):
    status: GoalStatus
    note: str = Field(min_length=1, max_length=4000)
    next_review_date: date | None = None


class MilestoneOut(Out):
    id: int
    status: GoalStatus
    note: str
    recorded_at: datetime
    recorded_by: UserBrief


class ActivityCounts(BaseModel):
    total: int
    completed: int


class GoalOut(Out):
    id: int
    plan_id: int
    title: str
    description: str | None
    expected_outcome: str | None
    baseline: str | None
    target_milestone: str | None
    status: GoalStatus
    review_date: date | None
    approved_for_parent: bool
    milestones: list[MilestoneOut] = []
    activity_counts: ActivityCounts | None = None


class FeedbackIn(In):
    content: str = Field(min_length=1, max_length=2000)


class FeedbackOut(Out):
    id: int
    content: str
    created_at: datetime
    author: UserBrief


Step = Annotated[str, Field(min_length=1, max_length=160)]


class ActivityTranslation(In):
    title: str = Field(min_length=1, max_length=200)
    instructions: str | None = Field(default=None, max_length=4000)
    steps: list[Step] | None = Field(default=None, max_length=8)


Translations = dict[Literal["ru", "kk"], ActivityTranslation]


class ActivityCreate(In):
    title: str = Field(min_length=1, max_length=200)
    instructions: str | None = Field(default=None, max_length=4000)
    goal_id: Id | None = None
    assignee_id: Id | None = None
    due_date: date | None = None
    child_visible: bool = False
    steps: list[Step] | None = Field(default=None, max_length=8)
    icon: Icon | None = None
    time_of_day: TimeOfDay | None = None
    translations: Translations | None = None


class ActivityUpdate(In):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    instructions: str | None = Field(default=None, max_length=4000)
    goal_id: Id | None = None
    assignee_id: Id | None = None
    due_date: date | None = None
    status: ActivityStatus | None = None
    child_visible: bool | None = None
    steps: list[Step] | None = Field(default=None, max_length=8)
    icon: Icon | None = None
    time_of_day: TimeOfDay | None = None
    translations: Translations | None = None


class ActivityOut(BaseModel):
    id: int
    plan_id: int
    child_id: int
    child_code: str
    goal_id: int | None
    goal_title: str | None
    title: str
    instructions: str | None
    assignee: UserBrief | None
    due_date: date | None
    status: ActivityStatus
    is_overdue: bool
    created_at: datetime
    completed_at: datetime | None
    child_visible: bool = False
    steps: list[str] | None = None
    icon: str | None = None
    time_of_day: str | None = None
    translations: dict | None = None
    feedback: list[FeedbackOut] = []


class PlanOut(BaseModel):
    id: int
    child_id: int
    child_code: str
    title: str
    description: str | None
    status: PlanStatus
    review_date: date | None
    created_at: datetime
    updated_at: datetime
    specialists: list[UserBrief]
    goals: list[GoalOut]
    activities: list[ActivityOut]


class ObservationIn(In):
    session_date: date
    goal_id: Id | None = None
    activities_performed: str | None = Field(default=None, max_length=4000)
    observations: str = Field(min_length=1, max_length=6000)
    follow_up: str | None = Field(default=None, max_length=4000)


class ObservationOut(Out):
    id: int
    plan_id: int
    child_id: int
    goal_id: int | None
    goal_title: str | None = None
    session_date: date
    activities_performed: str | None
    observations: str
    follow_up: str | None
    created_at: datetime
    specialist: UserBrief


class AuditOut(BaseModel):
    id: int
    action: str
    entity_type: str | None
    entity_id: int | None
    child_id: int | None
    child_code: str | None
    actor: UserBrief | None
    detail: dict | None
    created_at: datetime
