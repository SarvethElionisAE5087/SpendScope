"""The signed-in user's AI assistant: consent, conversations, questions and saving the
transactions it drafts (M5B; docs/API_DOCUMENTATION.md §3.13).

Another user's conversation or draft ID answers 404, exactly like one that does not exist.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.assistant import (
    AnswerRead,
    ConsentRead,
    ConsentUpdate,
    ConversationDetail,
    ConversationList,
    ConversationRead,
    QuestionCreate,
    UsageRead,
)
from app.schemas.transactions import TransactionCreate, TransactionRead
from app.services import assistant_service, transaction_service

router = APIRouter(
    prefix="/assistant",
    tags=["assistant"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("/consent")
def get_consent(user: CurrentUser, db: DbSession) -> ConsentRead:
    return assistant_service.get_consent(db, user)


@router.post("/consent")
def set_consent(body: ConsentUpdate, user: CurrentUser, db: DbSession) -> ConsentRead:
    """Turn the assistant on (`consent_version` must be the current one) or off. Turning it
    off deletes all of the user's conversations at once."""
    return assistant_service.set_consent(db, user, body.enabled, body.consent_version)


@router.get("/usage")
def get_usage(user: CurrentUser, db: DbSession) -> UsageRead:
    return assistant_service.usage(db, user)


@router.get("/conversations")
def list_conversations(
    user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=100)] = 50
) -> ConversationList:
    """Most recent first."""
    return ConversationList(items=assistant_service.list_conversations(db, user.id, limit))


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def start_conversation(user: CurrentUser, db: DbSession, response: Response) -> ConversationRead:
    """`403 ai_not_enabled` until the assistant is turned on."""
    conversation = assistant_service.start_conversation(db, user)
    response.headers["Location"] = f"/api/v1/assistant/conversations/{conversation.id}"
    return conversation


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> ConversationDetail:
    return assistant_service.get_conversation(db, user.id, conversation_id)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Deleted at once, with its messages."""
    assistant_service.delete_conversation(db, user.id, conversation_id)


@router.post("/conversations/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
def ask(
    conversation_id: uuid.UUID, body: QuestionCreate, user: CurrentUser, db: DbSession
) -> AnswerRead:
    """Ask a question; the answer comes back in the same response.

    `403 ai_not_enabled`, `429 ai_daily_limit_reached` (the user's questions for today are
    used up), `503 ai_unavailable_today` (the server-wide spending cap is reached) or
    `503 provider_unavailable` (the question is saved, but not answered or counted).
    """
    return assistant_service.ask(db, user, conversation_id, body.content)


@router.post("/messages/{draft_id}/confirm", status_code=status.HTTP_201_CREATED)
def confirm_draft(
    draft_id: uuid.UUID,
    body: TransactionCreate,
    user: CurrentUser,
    db: DbSession,
    response: Response,
) -> TransactionRead:
    """Save a transaction the assistant drafted (`source: "assistant"`), from the fields the
    user reviewed: the body is the same as `POST /transactions`. `draft_id` is the `id` of
    one of an answer's `drafts`. `409 draft_already_confirmed` the second time."""
    transaction = assistant_service.confirm_draft(db, user, draft_id, body.model_dump())
    response.headers["Location"] = f"/api/v1/transactions/{transaction.id}"
    return transaction_service.to_read(db, user.id, [transaction])[0]
