"""Request and response bodies for /api/v1/transactions (T-204, API_DOCUMENTATION.md §3.6, §3.7)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, field_validator

from app.schemas.common import MoneyInput, MoneyOutput, NoteText, reject_control_characters

TransactionType = Literal["income", "expense"]
PaymentMethod = Literal["cash", "card", "upi", "bank_transfer", "wallet", "other"]
Merchant = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    AfterValidator(reject_control_characters),
]


class CategorySummary(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None
    color: str | None


class IncomeSourceSummary(BaseModel):
    id: uuid.UUID
    name: str


class TransactionRead(BaseModel):
    id: uuid.UUID
    type: str
    amount: MoneyOutput
    currency: str
    occurred_on: date
    category: CategorySummary | None
    income_source: IncomeSourceSummary | None
    merchant: str | None
    note: str | None
    payment_method: str | None
    source: str
    recurring_rule_id: uuid.UUID | None
    # The receipt or UPI screenshot this transaction was confirmed from (T-521).
    receipt_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class TransactionTotals(BaseModel):
    """Sums over every transaction matching the filters, not just this page."""

    income: MoneyOutput
    expense: MoneyOutput


class TransactionPage(BaseModel):
    items: list[TransactionRead]
    # Pass as `cursor` to get the next page; null on the last page.
    next_cursor: str | None
    totals: TransactionTotals


class TransactionCreate(BaseModel):
    """Currency and source are not accepted: the MVP uses the profile's base currency, and
    transactions created through the API are always `manual`."""

    model_config = ConfigDict(extra="forbid")

    type: TransactionType
    amount: MoneyInput
    occurred_on: date
    category_id: uuid.UUID | None = None
    income_source_id: uuid.UUID | None = None
    merchant: Merchant | None = None
    note: NoteText | None = None
    payment_method: PaymentMethod | None = None


class TransactionUpdate(BaseModel):
    """Partial update. `null` clears an optional field; type, amount and date cannot be
    cleared. The result must still be a valid transaction (for example, an expense keeps an
    expense category)."""

    model_config = ConfigDict(extra="forbid")

    type: TransactionType | None = None
    amount: MoneyInput | None = None
    occurred_on: date | None = None
    category_id: uuid.UUID | None = None
    income_source_id: uuid.UUID | None = None
    merchant: Merchant | None = None
    note: NoteText | None = None
    payment_method: PaymentMethod | None = None

    @field_validator("type", "amount", "occurred_on")
    @classmethod
    def _cannot_be_cleared(cls, value: object) -> object:
        # Runs only for fields present in the request, so omitting them is fine.
        if value is None:
            raise ValueError("can be changed but not cleared")
        return value
