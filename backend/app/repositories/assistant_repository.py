"""Data access for the AI assistant (docs/DATABASE.md §4.17 to §4.19). Every query is scoped
to one user, except the spending total for the server-wide cap and the purge."""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import AiConversation, AiMessage, AiUsage, Transaction, UserFinancialProfile

# What the user sees of a conversation; tool messages stay internal (M5B step 2).
VISIBLE_ROLES = ("user", "assistant")


def lock_profile(db: Session, user_id: uuid.UUID) -> None:
    """Lock the user's profile row until the transaction ends, so two questions sent at the
    same moment cannot both take the last question of the day."""
    db.execute(
        select(UserFinancialProfile.user_id)
        .where(UserFinancialProfile.user_id == user_id)
        .with_for_update()
    )


def get_conversation(
    db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> AiConversation | None:
    return db.scalars(
        select(AiConversation).where(
            AiConversation.user_id == user_id, AiConversation.id == conversation_id
        )
    ).one_or_none()


def list_conversations(db: Session, user_id: uuid.UUID, limit: int) -> list[AiConversation]:
    """Most recent first."""
    return list(
        db.scalars(
            select(AiConversation)
            .where(AiConversation.user_id == user_id)
            .order_by(AiConversation.last_message_at.desc(), AiConversation.id.desc())
            .limit(limit)
        )
    )


def visible_messages(
    db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID, last: int | None = None
) -> list[AiMessage]:
    """The questions and answers, oldest first; with `last`, only the latest that many."""
    query = (
        select(AiMessage)
        .where(
            AiMessage.user_id == user_id,
            AiMessage.conversation_id == conversation_id,
            AiMessage.role.in_(VISIBLE_ROLES),
        )
        .order_by(AiMessage.created_at.desc(), AiMessage.id.desc())
    )
    if last is not None:
        query = query.limit(last)
    return list(reversed(db.scalars(query).all()))


def conversation_messages(
    db: Session, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> list[AiMessage]:
    """Every message, the hidden tool calls included, oldest first."""
    return list(
        db.scalars(
            select(AiMessage)
            .where(AiMessage.user_id == user_id, AiMessage.conversation_id == conversation_id)
            .order_by(AiMessage.created_at, AiMessage.id)
        )
    )


def get_draft_for_update(
    db: Session, user_id: uuid.UUID, message_id: uuid.UUID, tool_name: str
) -> AiMessage | None:
    """The user's drafting tool call, locked until the transaction ends so that one draft
    cannot be saved twice at the same moment."""
    return db.scalars(
        select(AiMessage)
        .where(
            AiMessage.user_id == user_id,
            AiMessage.id == message_id,
            AiMessage.role == "tool",
            AiMessage.tool_name == tool_name,
        )
        .with_for_update()
    ).one_or_none()


def live_transaction_ids(
    db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> set[uuid.UUID]:
    """Which of these transactions of the user still exist (not deleted)."""
    if not ids:
        return set()
    return set(
        db.scalars(
            select(Transaction.id).where(
                Transaction.user_id == user_id,
                Transaction.id.in_(ids),
                Transaction.deleted_at.is_(None),
            )
        )
    )


def delete_conversation(db: Session, conversation: AiConversation) -> None:
    """Its messages go with it (`ON DELETE CASCADE`)."""
    db.delete(conversation)


def delete_all_conversations(db: Session, user_id: uuid.UUID) -> int:
    """Every conversation of the user, with their messages; returns how many."""
    result = db.execute(delete(AiConversation).where(AiConversation.user_id == user_id))
    return int(result.rowcount)  # type: ignore[attr-defined]


def questions_since(db: Session, user_id: uuid.UUID, since: datetime) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(AiUsage)
            .where(AiUsage.user_id == user_id, AiUsage.created_at >= since)
        )
        or 0
    )


def spending_since(db: Session, since: datetime) -> int:
    """US$ millionths spent by all users together since the given moment."""
    return int(
        db.scalar(
            select(func.coalesce(func.sum(AiUsage.cost_micro_usd), 0)).where(
                AiUsage.created_at >= since
            )
        )
        or 0
    )


def purge_conversations_idle_since(db: Session, before: datetime) -> int:
    """Conversations whose last message is older than `before`, with their messages."""
    result = db.execute(delete(AiConversation).where(AiConversation.last_message_at < before))
    return int(result.rowcount)  # type: ignore[attr-defined]


def purge_usage_before(db: Session, before: datetime) -> int:
    result = db.execute(delete(AiUsage).where(AiUsage.created_at < before))
    return int(result.rowcount)  # type: ignore[attr-defined]
