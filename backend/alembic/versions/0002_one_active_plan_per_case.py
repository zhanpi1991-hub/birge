"""at most one active support plan per case

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    dup = bind.execute(
        sa.text("SELECT child_id FROM support_plans WHERE status = 'active' GROUP BY child_id HAVING COUNT(*) > 1")
    ).first()
    if dup:
        raise RuntimeError(
            f"Case {dup[0]} has more than one active plan; set all but one to on_hold/archived, then re-run the migration."
        )
    op.create_index(
        "uq_one_active_plan_per_child",
        "support_plans",
        ["child_id"],
        unique=True,
        sqlite_where=sa.text("status = 'active'"),
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("uq_one_active_plan_per_child", table_name="support_plans")
