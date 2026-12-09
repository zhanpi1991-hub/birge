"""BIRGE 2.0: child role, child space, help requests, sessions, report notes, language

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

OLD_ROLES = ("admin", "specialist", "parent")
NEW_ROLES = OLD_ROLES + ("child",)
OLD_CONSENT = ("data_processing", "parent_portal_access")
NEW_CONSENT = OLD_CONSENT + ("child_space_access", "ai_companion")


def _in(col, values):
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("language", sa.String(5), nullable=False, server_default="en"))
    with op.batch_alter_table("activities") as b:
        b.add_column(sa.Column("child_visible", sa.Boolean(), nullable=False, server_default=sa.false()))
        b.add_column(sa.Column("steps", sa.JSON(), nullable=True))
        b.add_column(sa.Column("icon", sa.String(20), nullable=True))
        b.add_column(sa.Column("time_of_day", sa.String(12), nullable=True))
        b.add_column(sa.Column("translations", sa.JSON(), nullable=True))
    with op.batch_alter_table("memberships") as b:
        b.drop_constraint("ck_membership_role", type_="check")
        b.create_check_constraint("ck_membership_role", _in("role", NEW_ROLES))
    with op.batch_alter_table("consent_records") as b:
        b.drop_constraint("ck_consent_type", type_="check")
        b.create_check_constraint("ck_consent_type", _in("consent_type", NEW_CONSENT))

    op.create_table(
        "child_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("child_id", sa.Integer(), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False, unique=True),
    )
    op.create_table(
        "feeling_checkins",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("child_id", sa.Integer(), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feeling", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(_in("feeling", ("happy", "calm", "tired", "worried", "upset")), name="ck_feeling"),
    )
    op.create_index("ix_feeling_checkins_child_id", "feeling_checkins", ["child_id"])
    op.create_table(
        "help_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("child_id", sa.Integer(), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("activity_id", sa.Integer(), sa.ForeignKey("activities.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target", sa.String(12), nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.CheckConstraint(_in("target", ("parent", "specialist")), name="ck_help_target"),
        sa.CheckConstraint(_in("status", ("open", "resolved")), name="ck_help_status"),
    )
    op.create_index("ix_help_requests_child_id", "help_requests", ["child_id"])
    op.create_table(
        "scheduled_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("child_id", sa.Integer(), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("specialist_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="45"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scheduled_sessions_child_id", "scheduled_sessions", ["child_id"])
    op.create_table(
        "report_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("child_id", sa.Integer(), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("shared_with_parent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approved_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            _in("kind", ("conclusion", "summary_draft", "review_questions", "adaptations", "recommendation")),
            name="ck_note_kind",
        ),
        sa.CheckConstraint(_in("source", ("specialist", "calculated_draft")), name="ck_note_source"),
    )
    op.create_index("ix_report_notes_child_id", "report_notes", ["child_id"])


def downgrade() -> None:
    for t in ("report_notes", "scheduled_sessions", "help_requests", "feeling_checkins", "child_accounts"):
        op.drop_table(t)
    with op.batch_alter_table("consent_records") as b:
        b.drop_constraint("ck_consent_type", type_="check")
        b.create_check_constraint("ck_consent_type", _in("consent_type", OLD_CONSENT))
    with op.batch_alter_table("memberships") as b:
        b.drop_constraint("ck_membership_role", type_="check")
        b.create_check_constraint("ck_membership_role", _in("role", OLD_ROLES))
    with op.batch_alter_table("activities") as b:
        for c in ("translations", "time_of_day", "icon", "steps", "child_visible"):
            b.drop_column(c)
    with op.batch_alter_table("users") as b:
        b.drop_column("language")
