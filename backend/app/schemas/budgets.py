"""Request and response bodies for /api/v1/budgets (T-301, docs/API_DOCUMENTATION.md §3.8)."""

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

from app.schemas.common import MoneyInput, MoneyOutput

# A calendar month such as "2026-11" (decision D-18).
MonthText = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
BudgetStatus = Literal["ok", "warning", "exceeded"]


def _sorted_unique(values: list[int]) -> list[int]:
    if len(set(values)) != len(values):
        raise ValueError("must not repeat a percentage")
    return sorted(values)


# Percentages of the limit at which the budget warns, such as [80, 100].
AlertThresholds = Annotated[
    list[Annotated[int, Field(ge=1, le=100)]],
    Field(min_length=1, max_length=5),
    AfterValidator(_sorted_unique),
]


class BudgetCategory(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None
    color: str | None


class BudgetRead(BaseModel):
    id: uuid.UUID
    # null for the overall monthly budget.
    category: BudgetCategory | None
    month: str
    amount: MoneyOutput
    repeats_monthly: bool
    alert_thresholds: list[int]
    # Computed from the month's expense transactions, never stored.
    spent: MoneyOutput
    # Negative when the budget is exceeded.
    remaining: MoneyOutput
    percent_used: str
    status: BudgetStatus


class BudgetMonth(BaseModel):
    month: str
    items: list[BudgetRead]
    overall: BudgetRead | None


class BudgetCreate(BaseModel):
    """Omit `category_id` for the overall monthly budget."""

    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID | None = None
    month: MonthText
    amount: MoneyInput
    repeats_monthly: bool = True
    alert_thresholds: AlertThresholds = Field(default_factory=lambda: [80, 100])


class BudgetUpdate(BaseModel):
    """Changes this month's budget only; earlier months keep their history (D-19)."""

    model_config = ConfigDict(extra="forbid")

    amount: MoneyInput | None = None
    repeats_monthly: bool | None = None
    alert_thresholds: AlertThresholds | None = None

    @field_validator("amount", "repeats_monthly", "alert_thresholds")
    @classmethod
    def _cannot_be_cleared(cls, value: object) -> object:
        if value is None:
            raise ValueError("can be changed but not cleared")
        return value
