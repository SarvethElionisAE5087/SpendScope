"""Request and response bodies for /api/v1/income-sources (T-202, API_DOCUMENTATION.md §3.5b)."""

import uuid
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.models import IncomeSource
from app.schemas.common import MoneyInput, MoneyOutput, reject_control_characters

IncomeKind = Literal["salary", "freelance", "business", "investment", "rental", "gift", "other"]
IncomeFrequency = Literal["weekly", "monthly", "yearly", "irregular"]
PayDay = Annotated[int, Field(ge=1, le=31)]
IncomeSourceName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(reject_control_characters),
]


class IncomeSourceRead(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    # Per period, in the user's base currency, as a decimal string such as "45000.00".
    expected_amount: MoneyOutput | None
    expected_frequency: str | None
    pay_day: int | None
    is_active: bool

    @classmethod
    def from_source(cls, source: IncomeSource) -> "IncomeSourceRead":
        return cls(
            id=source.id,
            name=source.name,
            kind=source.kind,
            expected_amount=source.expected_amount,
            expected_frequency=source.expected_frequency,
            pay_day=source.pay_day,
            is_active=source.is_active,
        )


class IncomeSourceList(BaseModel):
    items: list[IncomeSourceRead]


class IncomeSourceCreate(BaseModel):
    """Only the name and kind are required; nothing about amounts is (decision D-20)."""

    model_config = ConfigDict(extra="forbid")

    name: IncomeSourceName
    kind: IncomeKind
    expected_amount: MoneyInput | None = None
    expected_frequency: IncomeFrequency | None = None
    pay_day: PayDay | None = None


class IncomeSourceUpdate(BaseModel):
    """Partial update. `null` clears the optional amount, frequency or pay day; the name,
    kind and `is_active` can be changed but not cleared."""

    model_config = ConfigDict(extra="forbid")

    name: IncomeSourceName | None = None
    kind: IncomeKind | None = None
    expected_amount: MoneyInput | None = None
    expected_frequency: IncomeFrequency | None = None
    pay_day: PayDay | None = None
    is_active: bool | None = None

    @field_validator("name", "kind", "is_active")
    @classmethod
    def _cannot_be_cleared(cls, value: object) -> object:
        # Runs only for fields present in the request, so omitting them is fine.
        if value is None:
            raise ValueError("can be changed but not cleared")
        return value
