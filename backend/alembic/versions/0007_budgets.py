"""budgets: one row per category (or overall) per calendar month

Table from docs/DATABASE.md §4.8 (T-301, decisions D-18, D-19). The two partial unique
indexes make the database reject a second live budget for the same category and month, so
simultaneous requests cannot both create one. `month` is always the first day of a month.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-04

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "budgets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("repeats_monthly", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "alert_thresholds",
            postgresql.ARRAY(sa.SmallInteger()),
            server_default=sa.text("'{80,100}'"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "month = date_trunc('month', month)::date", name=op.f("budgets_month_first_day_ck")
        ),
        sa.CheckConstraint("amount > 0", name=op.f("budgets_amount_ck")),
        sa.CheckConstraint(
            "cardinality(alert_thresholds) BETWEEN 1 AND 5",
            name=op.f("budgets_alert_thresholds_ck"),
        ),
        # Same-owner reference (docs/DATABASE.md §3); NULL is the overall budget.
        sa.ForeignKeyConstraint(
            ["user_id", "category_id"],
            ["categories.user_id", "categories.id"],
            name=op.f("budgets_user_id_category_id_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("budgets_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("budgets_pkey")),
    )
    # At most one live budget per category per month (D-19).
    op.create_index(
        "budgets_user_id_category_id_month_uq",
        "budgets",
        ["user_id", "category_id", "month"],
        unique=True,
        postgresql_where=sa.text("category_id IS NOT NULL AND deleted_at IS NULL"),
    )
    # At most one live overall budget per month (NULLs are never equal in a unique index).
    op.create_index(
        "budgets_user_id_month_uq",
        "budgets",
        ["user_id", "month"],
        unique=True,
        postgresql_where=sa.text("category_id IS NULL AND deleted_at IS NULL"),
    )
    op.create_index(
        "budgets_user_id_month_idx",
        "budgets",
        ["user_id", "month"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("budgets_user_id_month_idx", table_name="budgets")
    op.drop_index("budgets_user_id_month_uq", table_name="budgets")
    op.drop_index("budgets_user_id_category_id_month_uq", table_name="budgets")
    op.drop_table("budgets")
