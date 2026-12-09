"""The AI assistant's conversations, messages and usage records (docs/DATABASE.md §4.17 to
§4.19; M5B, T-516).

- A conversation and its messages belong to one user; messages reference their
  conversation through a composite same-owner foreign key and go with it when it is deleted.
- Usage records count questions and spending for the daily limits (D-29). They hold no
  message text and are not tied to a conversation, so deleting conversations does not
  reset the limits.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

AI_MESSAGE_ROLES = ("user", "assistant", "tool")


class AiConversation(TimestampMixin, Base):
    __tablename__ = "ai_conversations"
    # Target of the messages' same-owner foreign key (docs/DATABASE.md §3).
    __table_args__ = (UniqueConstraint("user_id", "id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # The start of the first question; no AI call is spent on it.
    title: Mapped[str | None] = mapped_column(String(120))
    last_message_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AiMessage(TimestampMixin, Base):
    __tablename__ = "ai_messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "conversation_id"],
            ["ai_conversations.user_id", "ai_conversations.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "role IN (" + ", ".join(f"'{role}'" for role in AI_MESSAGE_ROLES) + ")", name="role"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    # Repeated from the conversation so every query can filter by owner directly.
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    conversation_id: Mapped[uuid.UUID]
    role: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    # Tool calls and their minimised results (step 2 of M5B, T-515) and drafts (T-522).
    tool_name: Mapped[str | None] = mapped_column(String(50))
    tool_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # For answers: the model that wrote them and the tokens they took.
    model: Mapped[str | None] = mapped_column(String(60))
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]


class AiUsage(TimestampMixin, Base):
    """One row per question the assistant answered; `created_at` is when it was asked."""

    __tablename__ = "ai_usage"
    __table_args__ = (
        CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="tokens"),
        CheckConstraint("cost_micro_usd >= 0", name="cost_micro_usd"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    model: Mapped[str | None] = mapped_column(String(60))
    input_tokens: Mapped[int] = mapped_column(server_default="0")
    output_tokens: Mapped[int] = mapped_column(server_default="0")
    # US$ millionths, rounded up: a whole number, so it is never mistaken for money in
    # rupees (Decimal columns are money, docs/DATABASE.md §1).
    cost_micro_usd: Mapped[int] = mapped_column(BigInteger, server_default="0")


# A user's conversations, most recent first.
Index(
    "ai_conversations_user_id_last_message_at_idx",
    AiConversation.user_id,
    AiConversation.last_message_at,
)
# A conversation's messages in order.
Index("ai_messages_conversation_id_created_at_idx", AiMessage.conversation_id, AiMessage.created_at)
# Questions per user today, and spending by everyone today.
Index("ai_usage_user_id_created_at_idx", AiUsage.user_id, AiUsage.created_at)
Index("ai_usage_created_at_idx", AiUsage.created_at)
