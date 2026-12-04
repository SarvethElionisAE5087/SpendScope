"""transactions: each user's income and expense records

Table from docs/DATABASE.md §4.7 (T-203). Amounts are NUMERIC(19,4) and always positive.
Categories and income sources are referenced through composite same-owner foreign keys on
(user_id, id), so the database rejects a transaction pointing at another user's rows
(docs/DATABASE.md §3). The foreign key for recurring_rule_id is added with recurring_rules
(Phase 2).

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-04

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LIVE = sa.text("deleted_at IS NULL")


def upgrade() -> None:
    op.create_table(
        "transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("income_source_id", sa.Uuid(), nullable=True),
        sa.Column("merchant", sa.String(length=120), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("payment_method", sa.String(length=20), nullable=True),
        sa.Column("source", sa.String(length=15), server_default="manual", nullable=False),
        sa.Column("recurring_rule_id", sa.Uuid(), nullable=True),
        sa.Column("recurring_occurrence_on", sa.Date(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint("type IN ('income', 'expense')", name=op.f("transactions_type_ck")),
        sa.CheckConstraint("amount > 0", name=op.f("transactions_amount_ck")),
        sa.CheckConstraint(
            "payment_method IN ('cash', 'card', 'upi', 'bank_transfer', 'wallet', 'other')",
            name=op.f("transactions_payment_method_ck"),
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'receipt', 'recurring', 'import')",
            name=op.f("transactions_source_ck"),
        ),
        # Every expense has a category; only income can come from an income source.
        sa.CheckConstraint(
            "type <> 'expense' OR category_id IS NOT NULL",
            name=op.f("transactions_expense_category_ck"),
        ),
        sa.CheckConstraint(
            "type = 'income' OR income_source_id IS NULL",
            name=op.f("transactions_income_source_ck"),
        ),
        # Same-owner references (docs/DATABASE.md §3); a NULL reference skips the check.
        sa.ForeignKeyConstraint(
            ["user_id", "category_id"],
            ["categories.user_id", "categories.id"],
            name=op.f("transactions_user_id_category_id_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id", "income_source_id"],
            ["income_sources.user_id", "income_sources.id"],
            name=op.f("transactions_user_id_income_source_id_fk"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("transactions_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("transactions_pkey")),
        sa.UniqueConstraint("user_id", "id", name=op.f("transactions_user_id_id_uq")),
        sa.UniqueConstraint(
            "user_id", "idempotency_key", name=op.f("transactions_user_id_idempotency_key_uq")
        ),
        sa.UniqueConstraint(
            "recurring_rule_id",
            "recurring_occurrence_on",
            name=op.f("transactions_recurring_rule_id_recurring_occurrence_on_uq"),
        ),
    )
    # Lists, newest first, with the ID as a tie-breaker for cursor pagination.
    op.create_index(
        "transactions_user_id_occurred_on_id_idx",
        "transactions",
        ["user_id", sa.literal_column("occurred_on DESC"), "id"],
        postgresql_where=_LIVE,
    )
    # Budgets and analytics: spending per category over a date range.
    op.create_index(
        "transactions_user_id_category_id_occurred_on_idx",
        "transactions",
        ["user_id", "category_id", "occurred_on"],
        postgresql_where=_LIVE,
    )
    # Income or expense totals over a date range.
    op.create_index(
        "transactions_user_id_type_occurred_on_idx",
        "transactions",
        ["user_id", "type", "occurred_on"],
        postgresql_where=_LIVE,
    )


def downgrade() -> None:
    op.drop_index("transactions_user_id_type_occurred_on_idx", table_name="transactions")
    op.drop_index("transactions_user_id_category_id_occurred_on_idx", table_name="transactions")
    op.drop_index("transactions_user_id_occurred_on_id_idx", table_name="transactions")
    op.drop_table("transactions")
