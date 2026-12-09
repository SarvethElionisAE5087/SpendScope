"""Response bodies for /api/v1/analytics (T-303, docs/API_DOCUMENTATION.md §3.10)."""

import uuid
from datetime import date

from pydantic import BaseModel, Field

from app.schemas.budgets import BudgetMonth
from app.schemas.common import MoneyOutput


class CategoryAmount(BaseModel):
    """Spending in a main category, its sub-categories included (D-25)."""

    category_id: uuid.UUID | None
    name: str
    icon: str | None
    color: str | None
    amount: MoneyOutput
    # Share of all spending in the period, 2 decimals.
    percent: str


class BudgetCounts(BaseModel):
    on_track: int
    warning: int
    exceeded: int


class GoalSummary(BaseModel):
    id: uuid.UUID
    name: str
    saved: MoneyOutput
    target: MoneyOutput
    percent: str
    status: str


class RecentTransaction(BaseModel):
    id: uuid.UUID
    type: str
    amount: MoneyOutput
    occurred_on: date
    merchant: str | None
    category_name: str | None


class Dashboard(BaseModel):
    month: str
    currency: str
    income_total: MoneyOutput
    expense_total: MoneyOutput
    # Income minus expenses; negative when spending is higher.
    net: MoneyOutput
    # Net as a share of income; null when there was no income.
    savings_rate_percent: str | None
    by_category: list[CategoryAmount]
    budgets: BudgetCounts
    goals: list[GoalSummary]
    recent_transactions: list[RecentTransaction]


class PeriodTotals(BaseModel):
    """Income and spending over any period, both dates inclusive (used by the AI assistant)."""

    date_from: date
    date_to: date
    currency: str
    income_total: MoneyOutput
    expense_total: MoneyOutput
    net: MoneyOutput
    savings_rate_percent: str | None
    transaction_count: int


class SpendingByCategory(BaseModel):
    date_from: date = Field(serialization_alias="from")
    date_to: date = Field(serialization_alias="to")
    currency: str
    total: MoneyOutput
    items: list[CategoryAmount]


class TrendMonth(BaseModel):
    month: str
    income: MoneyOutput
    expense: MoneyOutput
    net: MoneyOutput


class Trend(BaseModel):
    currency: str
    # Oldest first, ending with the current month; months without activity are zero.
    months: list[TrendMonth]


class CategoryChange(CategoryAmount):
    """A main category's spending this month and in the month before."""

    previous_amount: MoneyOutput


class MonthlySummary(BaseModel):
    """GET /reports/monthly/{month} (T-304): the month in review, compared with the one before."""

    month: str
    currency: str
    income_total: MoneyOutput
    expense_total: MoneyOutput
    net: MoneyOutput
    savings_rate_percent: str | None
    transaction_count: int
    # Spending per day: over the days so far for the current month, else the whole month.
    average_daily_expense: MoneyOutput
    previous_month: str
    previous_income_total: MoneyOutput
    previous_expense_total: MoneyOutput
    # Change in spending against the previous month; null when that month had none.
    expense_change_percent: str | None
    by_category: list[CategoryChange]
    budgets: BudgetMonth
    # Net goal contributions dated in the month (D-17: not spending).
    saved_to_goals: MoneyOutput
    largest_expenses: list[RecentTransaction]
