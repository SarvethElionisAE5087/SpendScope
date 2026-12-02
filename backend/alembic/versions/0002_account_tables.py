"""account tables: profiles, notification preferences, refresh tokens

Tables from docs/DATABASE.md §4.2, §4.13 and §4.3 (T-101). Each row belongs to a user and
is deleted with the user.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-02

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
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
        "user_financial_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        # India defaults (decision D-15); the user can change them.
        sa.Column("base_currency", sa.CHAR(length=3), server_default="INR", nullable=False),
        sa.Column("time_zone", sa.String(length=64), server_default="Asia/Kolkata", nullable=False),
        sa.Column("locale", sa.String(length=16), server_default="en-IN", nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=True),
        sa.Column("last_name", sa.String(length=100), nullable=True),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        sa.Column("country_code", sa.CHAR(length=2), nullable=True),
        sa.Column("occupation", sa.String(length=100), nullable=True),
        sa.Column("employment_type", sa.String(length=20), nullable=True),
        sa.Column("household_size", sa.SmallInteger(), nullable=True),
        sa.Column("dependents", sa.SmallInteger(), nullable=True),
        sa.Column("financial_goals_note", sa.Text(), nullable=True),
        sa.Column(
            "ai_assistant_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("ai_consent_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "employment_type IN ('salaried', 'self_employed', 'student', 'retired', 'other')",
            name=op.f("user_financial_profiles_employment_type_ck"),
        ),
        sa.CheckConstraint(
            "household_size BETWEEN 1 AND 50",
            name=op.f("user_financial_profiles_household_size_ck"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("user_financial_profiles_user_id_fk"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("user_financial_profiles_pkey")),
    )

    op.create_table(
        "notification_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("email_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("in_app_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("budget_alerts", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "recurring_reminders", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("goal_milestones", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        # Report and marketing emails are opt-in.
        sa.Column(
            "monthly_report_email", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "weekly_summary_email", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("product_updates", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("quiet_hours_start", sa.Time(), nullable=True),
        sa.Column("quiet_hours_end", sa.Time(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("notification_preferences_user_id_fk"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("notification_preferences_pkey")),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("device_name", sa.String(length=100), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("refresh_tokens_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("refresh_tokens_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("refresh_tokens_token_hash_uq")),
    )
    op.create_index(
        "refresh_tokens_user_id_family_id_idx",
        "refresh_tokens",
        ["user_id", "family_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("refresh_tokens_user_id_family_id_idx", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("notification_preferences")
    op.drop_table("user_financial_profiles")
