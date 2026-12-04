"""savings goals and their contributions

Tables from docs/DATABASE.md §4.9 and §4.10 (T-302, decision D-17). Contributions reference
their goal through a composite same-owner foreign key; a negative contribution is a
withdrawal. Contributions are separate from transactions, so saving is not spending.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-04

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column[sa.DateTime]]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "savings_goals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("target_amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("icon", sa.String(length=40), nullable=True),
        sa.Column("color", sa.CHAR(length=7), nullable=True),
        sa.Column("status", sa.String(length=10), server_default="active", nullable=False),
        sa.Column("achieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("color ~ '^#[0-9A-F]{6}$'", name=op.f("savings_goals_color_ck")),
        sa.CheckConstraint(
            "status IN ('active', 'achieved', 'paused', 'cancelled')",
            name=op.f("savings_goals_status_ck"),
        ),
        sa.CheckConstraint("target_amount > 0", name=op.f("savings_goals_target_amount_ck")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("savings_goals_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("savings_goals_pkey")),
        sa.UniqueConstraint("user_id", "id", name=op.f("savings_goals_user_id_id_uq")),
    )
    op.create_table(
        "goal_contributions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("goal_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("contributed_on", sa.Date(), nullable=False),
        sa.Column("note", sa.String(length=200), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("amount <> 0", name=op.f("goal_contributions_amount_ck")),
        # Same-owner reference (docs/DATABASE.md §3).
        sa.ForeignKeyConstraint(
            ["user_id", "goal_id"],
            ["savings_goals.user_id", "savings_goals.id"],
            name=op.f("goal_contributions_user_id_goal_id_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("goal_contributions_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("goal_contributions_pkey")),
    )
    op.create_index(
        "goal_contributions_user_id_goal_id_contributed_on_idx",
        "goal_contributions",
        ["user_id", "goal_id", "contributed_on"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "goal_contributions_user_id_goal_id_contributed_on_idx", table_name="goal_contributions"
    )
    op.drop_table("goal_contributions")
    op.drop_table("savings_goals")
