"""Request and response bodies for /api/v1/assistant (M5B; docs/API_DOCUMENTATION.md §3.13).

Never included: the owner's ID, token counts, costs, and the hidden tool messages
themselves. An answer shows only what was derived from them: its sources and drafts.
"""

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import LongText, MoneyOutput
from app.schemas.transactions import CategorySummary


class ConsentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    # The AI consent text the user agreed to; required to turn the assistant on.
    consent_version: str | None = Field(default=None, max_length=20)


class ConsentRead(BaseModel):
    # False also when the user agreed to an older consent text than the current one.
    enabled: bool
    consent_version: str | None
    consented_at: datetime | None
    # The version the app must show and send to turn the assistant on.
    current_version: str


class ConversationRead(BaseModel):
    id: uuid.UUID
    title: str | None
    created_at: datetime
    last_message_at: datetime


class ConversationList(BaseModel):
    items: list[ConversationRead]


class SourceRead(BaseModel):
    """A tool the answer is based on, with the period or month it looked at."""

    tool: str
    arguments: dict[str, Any]


class DraftRead(BaseModel):
    """A transaction the assistant drafted (F-47, T-522). Nothing is saved until the user
    reviews it and the app sends `POST /assistant/messages/{id}/confirm`."""

    # The draft's own ID, for confirm.
    id: uuid.UUID
    type: Literal["expense", "income"]
    amount: MoneyOutput
    currency: str
    occurred_on: date
    # As it is now; null if none was given or it has been deleted since.
    category: CategorySummary | None
    merchant: str | None
    status: Literal["proposed", "confirmed"]
    # The saved transaction; null until confirmed, or if it has been deleted since.
    transaction_id: uuid.UUID | None


class MessageRead(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    # Answers only: the tool calls that returned figures, in the order the model made them.
    sources: list[SourceRead] = []
    # Answers only: the transactions drafted for the user to check and save.
    drafts: list[DraftRead] = []


class ConversationDetail(ConversationRead):
    # Questions and answers, oldest first.
    messages: list[MessageRead]


class QuestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: LongText


class UsageRead(BaseModel):
    # Questions asked today, in the user's time zone (D-29).
    questions_today: int
    daily_limit: int


class AnswerRead(BaseModel):
    question: MessageRead
    # The answer, with its sources and drafts.
    message: MessageRead
    usage: UsageRead
