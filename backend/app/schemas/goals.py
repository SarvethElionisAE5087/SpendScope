"""Request and response bodies for /api/v1/goals (T-302, docs/API_DOCUMENTATION.md §3.9)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, field_validator

from app.schemas.common import (
    HexColor,
    IconName,
    MoneyInput,
    MoneyOutput,
    SignedMoneyInput,
    reject_control_characters,
)

GoalName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(reject_control_characters),
]
ContributionNote = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(reject_control_characters),
]
# "achieved" is set by the service when the target is reached, never by the user.
GoalStatusChoice = Literal["active", "paused", "cancelled"]


class GoalRead(BaseModel):
    id: uuid.UUID
    name: str
    target_amount: MoneyOutput
    currency: str
    target_date: date | None
    icon: str | None
    color: str | None
    status: str
    achieved_at: datetime | None
    # Sum of the live contributions.
    saved: MoneyOutput
    # Zero once the target is reached.
    remaining: MoneyOutput
    percent: str


class GoalList(BaseModel):
    items: list[GoalRead]


class GoalCreate(BaseModel):
    """The currency is the profile's base currency."""

    model_config = ConfigDict(extra="forbid")

    name: GoalName
    target_amount: MoneyInput
    target_date: date | None = None
    icon: IconName | None = None
    color: HexColor | None = None


class GoalUpdate(BaseModel):
    """Partial update; `null` clears the target date, icon or colour."""

    model_config = ConfigDict(extra="forbid")

    name: GoalName | None = None
    target_amount: MoneyInput | None = None
    target_date: date | None = None
    icon: IconName | None = None
    color: HexColor | None = None
    status: GoalStatusChoice | None = None

    @field_validator("name", "target_amount", "status")
    @classmethod
    def _cannot_be_cleared(cls, value: object) -> object:
        if value is None:
            raise ValueError("can be changed but not cleared")
        return value


class GoalProgress(BaseModel):
    saved: MoneyOutput
    target: MoneyOutput
    percent: str
    status: str


class ContributionRead(BaseModel):
    id: uuid.UUID
    goal_id: uuid.UUID
    # Negative for a withdrawal.
    amount: MoneyOutput
    contributed_on: date
    note: str | None


class ContributionList(BaseModel):
    items: list[ContributionRead]


class ContributionCreated(ContributionRead):
    goal_progress: GoalProgress


class ContributionCreate(BaseModel):
    """A negative amount is a withdrawal; it cannot take the saved total below zero."""

    model_config = ConfigDict(extra="forbid")

    amount: SignedMoneyInput
    contributed_on: date
    note: ContributionNote | None = None
