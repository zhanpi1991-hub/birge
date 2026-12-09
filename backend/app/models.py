from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime, utcnow

ROLES = ("admin", "specialist", "parent", "child")
CHILD_STATUSES = ("active", "paused", "closed")
PLAN_STATUSES = ("draft", "active", "on_hold", "completed", "archived")
GOAL_STATUSES = ("not_started", "in_progress", "milestone_reached", "needs_review", "discontinued")
ACTIVITY_STATUSES = ("pending", "in_progress", "completed", "cancelled")
CONSENT_TYPES = ("data_processing", "parent_portal_access", "child_space_access", "ai_companion")
CONSENT_STATUSES = ("pending", "granted", "withdrawn")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    language: Mapped[str] = mapped_column(String(5), default="en", server_default="en", nullable=False)
    memberships: Mapped[list["Membership"]] = relationship(back_populates="user")


class Membership(TimestampMixin, Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "organization_id"),
        CheckConstraint(_in("role", ROLES), name="ck_membership_role"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    user: Mapped[User] = relationship(back_populates="memberships")
    organization: Mapped[Organization] = relationship()


class ChildProfile(TimestampMixin, Base):
    __tablename__ = "child_profiles"
    __table_args__ = (
        UniqueConstraint("organization_id", "case_code"),
        CheckConstraint(_in("status", CHILD_STATUSES), name="ck_child_status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    case_code: Mapped[str] = mapped_column(String(40), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    age_range: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    admin_notes: Mapped[str | None] = mapped_column(Text)
    assignments: Mapped[list["CaseAssignment"]] = relationship(back_populates="child")
    parent_links: Mapped[list["ParentChild"]] = relationship(back_populates="child")
    consents: Mapped[list["ConsentRecord"]] = relationship(back_populates="child")


class CaseAssignment(TimestampMixin, Base):
    __tablename__ = "case_assignments"
    __table_args__ = (UniqueConstraint("child_id", "specialist_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    specialist_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    child: Mapped[ChildProfile] = relationship(back_populates="assignments")
    specialist: Mapped[User] = relationship()


class ParentChild(TimestampMixin, Base):
    __tablename__ = "parent_children"
    __table_args__ = (UniqueConstraint("child_id", "parent_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    relationship_label: Mapped[str | None] = mapped_column(String(60))
    child: Mapped[ChildProfile] = relationship(back_populates="parent_links")
    parent: Mapped[User] = relationship()


class ConsentRecord(TimestampMixin, Base):
    __tablename__ = "consent_records"
    __table_args__ = (
        CheckConstraint(_in("consent_type", CONSENT_TYPES), name="ck_consent_type"),
        CheckConstraint(_in("status", CONSENT_STATUSES), name="ck_consent_status"),
        Index("ix_consent_child_type", "child_id", "consent_type"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    consent_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    granted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    withdrawn_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    recorded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(String(500))
    child: Mapped[ChildProfile] = relationship(back_populates="consents")


class SupportPlan(TimestampMixin, Base):
    __tablename__ = "support_plans"
    __table_args__ = (
        CheckConstraint(_in("status", PLAN_STATUSES), name="ck_plan_status"),
        # At most one active plan per case, enforced by the database (the API checks it first for a clear message).
        Index(
            "uq_one_active_plan_per_child",
            "child_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    review_date: Mapped[date | None] = mapped_column(Date)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    child: Mapped[ChildProfile] = relationship()
    created_by: Mapped[User] = relationship()
    specialist_links: Mapped[list["PlanSpecialist"]] = relationship(back_populates="plan", cascade="all, delete-orphan")
    goals: Mapped[list["Goal"]] = relationship(back_populates="plan", cascade="all, delete-orphan", order_by="Goal.id")
    activities: Mapped[list["Activity"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="Activity.id"
    )


class PlanSpecialist(Base):
    __tablename__ = "plan_specialists"
    __table_args__ = (UniqueConstraint("plan_id", "specialist_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("support_plans.id", ondelete="CASCADE"), index=True)
    specialist_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    plan: Mapped[SupportPlan] = relationship(back_populates="specialist_links")
    specialist: Mapped[User] = relationship()


class Goal(TimestampMixin, Base):
    __tablename__ = "goals"
    __table_args__ = (CheckConstraint(_in("status", GOAL_STATUSES), name="ck_goal_status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("support_plans.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    expected_outcome: Mapped[str | None] = mapped_column(Text)
    baseline: Mapped[str | None] = mapped_column(Text)
    target_milestone: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="not_started", nullable=False)
    review_date: Mapped[date | None] = mapped_column(Date)
    approved_for_parent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    plan: Mapped[SupportPlan] = relationship(back_populates="goals")
    milestones: Mapped[list["GoalMilestone"]] = relationship(
        back_populates="goal", cascade="all, delete-orphan", order_by="GoalMilestone.recorded_at"
    )
    activities: Mapped[list["Activity"]] = relationship(back_populates="goal")


class GoalMilestone(Base):
    """A documented milestone entry written by a specialist (not derived from tasks)."""

    __tablename__ = "goal_milestones"
    __table_args__ = (CheckConstraint(_in("status", GOAL_STATUSES), name="ck_milestone_status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete="CASCADE"), index=True)
    recorded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    goal: Mapped[Goal] = relationship(back_populates="milestones")
    recorded_by: Mapped[User] = relationship()


class Activity(TimestampMixin, Base):
    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint(_in("status", ACTIVITY_STATUSES), name="ck_activity_status"),
        Index("ix_activity_plan_status", "plan_id", "status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("support_plans.id", ondelete="CASCADE"), index=True)
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("goals.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    instructions: Mapped[str | None] = mapped_column(Text)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # Child Space: only activities a specialist/admin explicitly approves are shown to the child.
    child_visible: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    steps: Mapped[list | None] = mapped_column(JSON)
    icon: Mapped[str | None] = mapped_column(String(20))
    time_of_day: Mapped[str | None] = mapped_column(String(12))
    # Optional reviewed translations for the child: {"ru": {"title", "steps", "instructions"}, "kk": {...}}
    translations: Mapped[dict | None] = mapped_column(JSON)
    plan: Mapped[SupportPlan] = relationship(back_populates="activities")
    goal: Mapped[Goal | None] = relationship(back_populates="activities")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id])
    completed_by: Mapped[User | None] = relationship(foreign_keys=[completed_by_id])
    feedback: Mapped[list["ActivityFeedback"]] = relationship(
        back_populates="activity", cascade="all, delete-orphan", order_by="ActivityFeedback.created_at"
    )


class ActivityFeedback(Base):
    __tablename__ = "activity_feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    activity: Mapped[Activity] = relationship(back_populates="feedback")
    author: Mapped[User] = relationship()


class SessionObservation(Base):
    __tablename__ = "session_observations"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("support_plans.id", ondelete="CASCADE"), index=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    goal_id: Mapped[int | None] = mapped_column(ForeignKey("goals.id", ondelete="SET NULL"))
    specialist_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    activities_performed: Mapped[str | None] = mapped_column(Text)
    observations: Mapped[str] = mapped_column(Text, nullable=False)
    follow_up: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    specialist: Mapped[User] = relationship()
    goal: Mapped[Goal | None] = relationship()


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_org_created", "organization_id", "created_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    child_id: Mapped[int | None] = mapped_column(ForeignKey("child_profiles.id", ondelete="SET NULL"))
    detail: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    actor: Mapped[User | None] = relationship()


# ----------------------------------------------------------------- BIRGE 2.0
FEELINGS = ("happy", "calm", "tired", "worried", "upset")
HELP_TARGETS = ("parent", "specialist")
NOTE_KINDS = ("conclusion", "summary_draft", "review_questions", "adaptations", "recommendation")


class ChildAccount(Base):
    """Links a login with role 'child' to exactly one child profile."""

    __tablename__ = "child_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), unique=True, nullable=False)
    user: Mapped[User] = relationship()
    child: Mapped[ChildProfile] = relationship()


class FeelingCheckin(Base):
    """A one-tap feeling picked from a fixed list. No free text, so nothing private can be typed in."""

    __tablename__ = "feeling_checkins"
    __table_args__ = (CheckConstraint(_in("feeling", FEELINGS), name="ck_feeling"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    feeling: Mapped[str] = mapped_column(String(12), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class HelpRequest(Base):
    __tablename__ = "help_requests"
    __table_args__ = (
        CheckConstraint(_in("target", HELP_TARGETS), name="ck_help_target"),
        CheckConstraint(_in("status", ("open", "acknowledged", "resolved")), name="ck_help_status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    activity_id: Mapped[int | None] = mapped_column(ForeignKey("activities.id", ondelete="SET NULL"))
    target: Mapped[str] = mapped_column(String(12), nullable=False)
    status: Mapped[str] = mapped_column(String(14), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    acknowledged_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    activity: Mapped[Activity | None] = relationship()


class ScheduledSession(TimestampMixin, Base):
    """An upcoming support session shown to the family."""

    __tablename__ = "scheduled_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    specialist_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    specialist: Mapped[User] = relationship()


class ReportNote(TimestampMixin, Base):
    """Specialist-approved text attached to a case: own conclusions, or a calculated draft the specialist reviewed."""

    __tablename__ = "report_notes"
    __table_args__ = (
        CheckConstraint(_in("kind", NOTE_KINDS), name="ck_note_kind"),
        CheckConstraint(_in("source", ("specialist", "calculated_draft")), name="ck_note_source"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    shared_with_parent: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    approved_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[User] = relationship()


class InsightReview(Base):
    """A specialist's review of one calculated insight. Append-only: the latest review per (child, insight_key) wins.

    Reviewing records an interpretation and an optional follow-up. It never changes goals, plans or activities.
    """

    __tablename__ = "insight_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    insight_key: Mapped[str] = mapped_column(String(120), nullable=False)
    insight_type: Mapped[str] = mapped_column(String(24), nullable=False)
    period_from: Mapped[date] = mapped_column(Date, nullable=False)
    period_to: Mapped[date] = mapped_column(Date, nullable=False)
    evidence_ids: Mapped[list] = mapped_column(JSON, nullable=False)  # server-computed snapshot, e.g. ["observation:4"]
    interpretation: Mapped[str | None] = mapped_column(Text)
    follow_up: Mapped[str | None] = mapped_column(Text)
    follow_up_due: Mapped[date | None] = mapped_column(Date)
    follow_up_done_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    reviewed_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    reviewed_by: Mapped[User] = relationship()


REPORT_STATUSES = ("draft", "approved")
MESSAGE_KINDS = ("observation", "feedback", "question")


class Report(TimestampMixin, Base):
    """A specialist's case report. A draft is private to its author; approval freezes it.

    `snapshot` holds the generated facts and calculated metrics (with evidence references), `edits` holds the
    specialist's own text. On approval `family_content` is computed once and frozen: it is the only thing a parent can
    ever read, so later record changes or edits cannot widen what the family sees.
    """

    __tablename__ = "reports"
    __table_args__ = (CheckConstraint(_in("status", REPORT_STATUSES), name="ck_report_status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    period_from: Mapped[date] = mapped_column(Date, nullable=False)
    period_to: Mapped[date] = mapped_column(Date, nullable=False)
    evidence_days: Mapped[int] = mapped_column(Integer, default=21, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="draft", nullable=False)
    selection: Mapped[dict] = mapped_column(JSON, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    edits: Mapped[dict] = mapped_column(JSON, nullable=False)
    family_content: Mapped[dict | None] = mapped_column(JSON)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    shared_with_family: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    shared_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    approved_by: Mapped[User | None] = relationship(foreign_keys=[approved_by_id])


class FamilyMessage(Base):
    """An observation, feedback or question a parent sends to the child's assigned specialists.

    Kept apart from the clinical record and excluded from analytics and reports.
    """

    __tablename__ = "family_messages"
    __table_args__ = (CheckConstraint(_in("kind", MESSAGE_KINDS), name="ck_family_message_kind"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    activity_id: Mapped[int | None] = mapped_column(ForeignKey("activities.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    read_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    parent: Mapped[User] = relationship(foreign_keys=[parent_id])
    activity: Mapped[Activity | None] = relationship()
