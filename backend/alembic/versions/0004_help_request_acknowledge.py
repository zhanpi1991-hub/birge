"""Help-request inbox: an 'acknowledged' status plus who/when acknowledged

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _in(col, values):
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    with op.batch_alter_table("help_requests") as b:
        b.add_column(sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True))
        b.add_column(
            sa.Column("acknowledged_by_id", sa.Integer(), sa.ForeignKey("users.id", name="fk_help_ack_user"), nullable=True)
        )
        b.alter_column("status", existing_type=sa.String(10), type_=sa.String(14), existing_nullable=False)
        b.drop_constraint("ck_help_status", type_="check")
        b.create_check_constraint("ck_help_status", _in("status", ("open", "acknowledged", "resolved")))


def downgrade() -> None:
    with op.batch_alter_table("help_requests") as b:
        b.drop_constraint("ck_help_status", type_="check")
        b.create_check_constraint("ck_help_status", _in("status", ("open", "resolved")))
    op.execute("UPDATE help_requests SET status = 'open' WHERE status = 'acknowledged'")
    with op.batch_alter_table("help_requests") as b:
        b.drop_column("acknowledged_by_id")
        b.drop_column("acknowledged_at")
