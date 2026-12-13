"""AI assistant: conversations, messages, usage records and the consent version

Tables from docs/DATABASE.md §4.17 to §4.19 (M5B step 1, T-516). Messages belong to their
conversation through a composite same-owner foreign key and are deleted with it. Usage
records hold no message text; they count questions and spending for the daily limits
(D-29). `user_financial_profiles.ai_consent_version` records which AI consent text the user
agreed to.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-09

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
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
    op.add_column(
        "user_financial_profiles",
        sa.Column("ai_consent_version", sa.String(length=20), nullable=True),
    )

    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=True),
        sa.Column(
            "last_message_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("ai_conversations_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("ai_conversations_pkey")),
        sa.UniqueConstraint("user_id", "id", name=op.f("ai_conversations_user_id_id_uq")),
    )
    op.create_index(
        "ai_conversations_user_id_last_message_at_idx",
        "ai_conversations",
        ["user_id", "last_message_at"],
    )

    op.create_table(
        "ai_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tool_name", sa.String(length=50), nullable=True),
        sa.Column("tool_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("model", sa.String(length=60), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "role IN ('user', 'assistant', 'tool')", name=op.f("ai_messages_role_ck")
        ),
        # Same-owner reference; deleting the conversation deletes its messages.
        sa.ForeignKeyConstraint(
            ["user_id", "conversation_id"],
            ["ai_conversations.user_id", "ai_conversations.id"],
            name=op.f("ai_messages_user_id_conversation_id_fk"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("ai_messages_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("ai_messages_pkey")),
    )
    op.create_index(
        "ai_messages_conversation_id_created_at_idx",
        "ai_messages",
        ["conversation_id", "created_at"],
    )

    op.create_table(
        "ai_usage",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("model", sa.String(length=60), nullable=True),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cost_micro_usd", sa.BigInteger(), server_default="0", nullable=False),
        *_timestamps(),
        sa.CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0", name=op.f("ai_usage_tokens_ck")
        ),
        sa.CheckConstraint("cost_micro_usd >= 0", name=op.f("ai_usage_cost_micro_usd_ck")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("ai_usage_user_id_fk"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("ai_usage_pkey")),
    )
    op.create_index("ai_usage_user_id_created_at_idx", "ai_usage", ["user_id", "created_at"])
    op.create_index("ai_usage_created_at_idx", "ai_usage", ["created_at"])


def downgrade() -> None:
    op.drop_index("ai_usage_created_at_idx", table_name="ai_usage")
    op.drop_index("ai_usage_user_id_created_at_idx", table_name="ai_usage")
    op.drop_table("ai_usage")
    op.drop_index("ai_messages_conversation_id_created_at_idx", table_name="ai_messages")
    op.drop_table("ai_messages")
    op.drop_index("ai_conversations_user_id_last_message_at_idx", table_name="ai_conversations")
    op.drop_table("ai_conversations")
    op.drop_column("user_financial_profiles", "ai_consent_version")
