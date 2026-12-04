"""income sources: where each user's income comes from

Table from docs/DATABASE.md §4.5 (T-202). Only the name and kind are required; the expected
amount, frequency and pay day are optional (decision D-20). Money is NUMERIC(19,4).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "income_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("expected_amount", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("expected_frequency", sa.String(length=10), nullable=True),
        sa.Column("pay_day", sa.SmallInteger(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "expected_frequency IN ('weekly', 'monthly', 'yearly', 'irregular')",
            name=op.f("income_sources_expected_frequency_ck"),
        ),
        sa.CheckConstraint(
            "kind IN ('salary', 'freelance', 'business', 'investment', 'rental', 'gift', 'other')",
            name=op.f("income_sources_kind_ck"),
        ),
        sa.CheckConstraint("expected_amount > 0", name=op.f("income_sources_expected_amount_ck")),
        sa.CheckConstraint("pay_day BETWEEN 1 AND 31", name=op.f("income_sources_pay_day_ck")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("income_sources_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("income_sources_pkey")),
        # Target of same-owner foreign keys from transactions (docs/DATABASE.md §3).
        sa.UniqueConstraint("user_id", "id", name=op.f("income_sources_user_id_id_uq")),
    )
    # Case-insensitive unique names per user, ignoring deleted sources.
    op.create_index(
        "income_sources_user_id_name_uq",
        "income_sources",
        ["user_id", sa.literal_column("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("income_sources_user_id_name_uq", table_name="income_sources")
    op.drop_table("income_sources")
