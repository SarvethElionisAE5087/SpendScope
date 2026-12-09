"""Request and response bodies for /api/v1/assistant (M5B; docs/API_DOCUMENTATION.md §3.13).

Never included: the owner's ID, token counts, costs, and tool messages (they stay on the
server).
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import LongText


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


class MessageRead(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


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


class SourceRead(BaseModel):
    """A tool the answer is based on, with the period or month it looked at."""

    tool: str
    arguments: dict[str, Any]


class AnswerRead(BaseModel):
    question: MessageRead
    message: MessageRead
    # The tool calls that returned figures, in the order the model made them.
    sources: list[SourceRead]
    usage: UsageRead
