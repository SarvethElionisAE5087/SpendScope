"""Dashboard, spending by category and income/expense trend (T-303, API_DOCUMENTATION.md §3.10).

All figures are computed from live transactions on read. Spending in a sub-category is
counted in its main category (D-25). Savings goal contributions are not spending (D-17).
"""

import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.errors import ValidationFailedError
from app.models import Category, Transaction, User
from app.repositories import analytics_repository as repo
from app.repositories import budget_repository
from app.schemas.analytics import (
    BudgetCounts,
    CategoryAmount,
    CategoryChange,
    Dashboard,
    GoalSummary,
    MonthlySummary,
    PeriodTotals,
    RecentTransaction,
    SpendingByCategory,
    Trend,
    TrendMonth,
)
from app.services import budget_service, goal_service, user_service

RECENT_LIMIT = 5
LARGEST_LIMIT = 3
MAX_TREND_MONTHS = 24


def _percent(part: Decimal, whole: Decimal) -> str:
    if whole == 0:
        return "0.00"
    return str((part * 100 / whole).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def add_months(month: date, count: int) -> date:
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)


def _by_category(
    db: Session, user_id: uuid.UUID, sums: dict[uuid.UUID | None, Decimal]
) -> list[CategoryAmount]:
    """Roll sub-categories into their main category; largest first."""
    categories: dict[uuid.UUID, Category] = {
        c.id: c for c in budget_repository.categories_for_user(db, user_id)
    }
    rolled: dict[uuid.UUID | None, Decimal] = {}
    for category_id, amount in sums.items():
        category = categories.get(category_id) if category_id else None
        top = category.parent_id if category and category.parent_id else category_id
        rolled[top] = rolled.get(top, Decimal(0)) + amount
    total = sum(rolled.values(), Decimal(0))
    items = []
    for category_id, amount in rolled.items():
        category = categories.get(category_id) if category_id else None
        items.append(
            CategoryAmount(
                category_id=category_id,
                name=category.name if category else "Uncategorised",
                icon=category.icon if category else None,
                color=category.color if category else None,
                amount=amount,
                percent=_percent(amount, total),
            )
        )
    return sorted(items, key=lambda item: (-item.amount, item.name.lower()))


def dashboard(db: Session, user: User, month: date) -> Dashboard:
    end = budget_repository.next_month(month)
    totals = repo.totals_by_type(db, user.id, month, end)
    income = totals.get("income", Decimal(0))
    expense = totals.get("expense", Decimal(0))
    net = income - expense

    budgets = budget_service.list_month(db, user.id, month)
    statuses = [b.status for b in budgets.items] + (
        [budgets.overall.status] if budgets.overall else []
    )
    goals = [g for g in goal_service.list_goals(db, user.id) if g.status in {"active", "achieved"}]
    category_names = {c.id: c.name for c in budget_repository.categories_for_user(db, user.id)}

    return Dashboard(
        month=month.strftime("%Y-%m"),
        currency=user_service.get_profile(db, user).base_currency,
        income_total=income,
        expense_total=expense,
        net=net,
        savings_rate_percent=_percent(net, income) if income > 0 else None,
        by_category=_by_category(db, user.id, repo.expense_by_category(db, user.id, month, end)),
        budgets=BudgetCounts(
            on_track=statuses.count("ok"),
            warning=statuses.count("warning"),
            exceeded=statuses.count("exceeded"),
        ),
        goals=[
            GoalSummary(
                id=g.id,
                name=g.name,
                saved=g.saved,
                target=g.target_amount,
                percent=g.percent,
                status=g.status,
            )
            for g in goals
        ],
        recent_transactions=_listed(repo.recent(db, user.id, RECENT_LIMIT), category_names),
    )


def _listed(
    transactions: list[Transaction], category_names: dict[uuid.UUID, str]
) -> list[RecentTransaction]:
    return [
        RecentTransaction(
            id=t.id,
            type=t.type,
            amount=t.amount,
            occurred_on=t.occurred_on,
            merchant=t.merchant,
            category_name=category_names.get(t.category_id) if t.category_id else None,
        )
        for t in transactions
    ]


def monthly_summary(db: Session, user: User, month: date) -> MonthlySummary:
    """The month in review (T-304), with the previous month for comparison."""
    profile = user_service.get_profile(db, user)
    end = budget_repository.next_month(month)
    previous = add_months(month, -1)
    totals = repo.totals_by_type(db, user.id, month, end)
    before = repo.totals_by_type(db, user.id, previous, month)
    income = totals.get("income", Decimal(0))
    expense = totals.get("expense", Decimal(0))
    previous_expense = before.get("expense", Decimal(0))

    today = datetime.now(UTC).astimezone(ZoneInfo(profile.time_zone)).date()
    days = (_day_after(today) if month <= today < end else end).toordinal() - month.toordinal()
    average = (expense / days).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    current = {
        c.category_id: c
        for c in _by_category(db, user.id, repo.expense_by_category(db, user.id, month, end))
    }
    earlier = {
        c.category_id: c.amount
        for c in _by_category(db, user.id, repo.expense_by_category(db, user.id, previous, month))
    }
    category_names = {c.id: c.name for c in budget_repository.categories_for_user(db, user.id)}

    return MonthlySummary(
        month=month.strftime("%Y-%m"),
        currency=profile.base_currency,
        income_total=income,
        expense_total=expense,
        net=income - expense,
        savings_rate_percent=_percent(income - expense, income) if income > 0 else None,
        transaction_count=repo.count_in_period(db, user.id, month, end),
        average_daily_expense=average,
        previous_month=previous.strftime("%Y-%m"),
        previous_income_total=before.get("income", Decimal(0)),
        previous_expense_total=previous_expense,
        expense_change_percent=(
            _percent(expense - previous_expense, previous_expense) if previous_expense > 0 else None
        ),
        by_category=[
            CategoryChange(**item.model_dump(), previous_amount=earlier.get(key, Decimal(0)))
            for key, item in current.items()
        ],
        budgets=budget_service.list_month(db, user.id, month),
        saved_to_goals=repo.contributions_total(db, user.id, month, end),
        largest_expenses=_listed(
            repo.largest_expenses(db, user.id, month, end, LARGEST_LIMIT), category_names
        ),
    )


def period_totals(db: Session, user: User, date_from: date, date_to: date) -> PeriodTotals:
    """Income, spending and net between two dates, both inclusive."""
    end = _day_after(date_to)
    totals = repo.totals_by_type(db, user.id, date_from, end)
    income = totals.get("income", Decimal(0))
    expense = totals.get("expense", Decimal(0))
    return PeriodTotals(
        date_from=date_from,
        date_to=date_to,
        currency=user_service.get_profile(db, user).base_currency,
        income_total=income,
        expense_total=expense,
        net=income - expense,
        savings_rate_percent=_percent(income - expense, income) if income > 0 else None,
        transaction_count=repo.count_in_period(db, user.id, date_from, end),
    )


def spending_by_category(
    db: Session, user: User, date_from: date | None, date_to: date | None
) -> SpendingByCategory:
    """Both dates are inclusive; a missing one defaults to the current month's first or last day."""
    month = budget_service.current_month(db, user)
    date_from = date_from or month
    date_to = date_to or _last_day(month)
    if date_from > date_to:
        message = "The start date must not be after the end date."
        raise ValidationFailedError(message, errors=[{"field": "from", "message": message}])
    sums = repo.expense_by_category(db, user.id, date_from, _day_after(date_to))
    return SpendingByCategory(
        date_from=date_from,
        date_to=date_to,
        currency=user_service.get_profile(db, user).base_currency,
        total=sum(sums.values(), Decimal(0)),
        items=_by_category(db, user.id, sums),
    )


def _last_day(month: date) -> date:
    return date.fromordinal(add_months(month, 1).toordinal() - 1)


def _day_after(day: date) -> date:
    return date.fromordinal(day.toordinal() + 1)


def trend(db: Session, user: User, months: int) -> Trend:
    """Income and expenses per month for the last `months` months, oldest first."""
    if not 1 <= months <= MAX_TREND_MONTHS:
        raise ValidationFailedError(
            f"Choose 1 to {MAX_TREND_MONTHS} months.",
            errors=[{"field": "months", "message": f"Choose 1 to {MAX_TREND_MONTHS} months."}],
        )
    last = budget_service.current_month(db, user)
    first = add_months(last, -(months - 1))
    sums = repo.monthly_totals(db, user.id, first, add_months(last, 1))
    result = []
    for index in range(months):
        month = add_months(first, index)
        income = sums.get((month, "income"), Decimal(0))
        expense = sums.get((month, "expense"), Decimal(0))
        result.append(
            TrendMonth(
                month=month.strftime("%Y-%m"), income=income, expense=expense, net=income - expense
            )
        )
    return Trend(currency=user_service.get_profile(db, user).base_currency, months=result)
