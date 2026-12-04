"""Calendar-month budgets with computed status (T-301, docs/DATABASE.md §4.8, D-18, D-19).

- A category budget is for a top-level expense category; its "spent" includes the
  category's sub-categories, so nothing is counted twice (D-25).
- The overall budget (no category) covers every expense in the month.
- Status: `ok` below the first alert threshold, `warning` from it, `exceeded` once spent
  is above the limit.
- Repeating budgets are copied into a month the first time it is read.
"""

import uuid
from collections.abc import Mapping
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.models import Budget, Category, User
from app.repositories import budget_repository as repo
from app.repositories import category_repository
from app.schemas.budgets import BudgetCategory, BudgetMonth, BudgetRead, BudgetStatus
from app.services import user_service

_UNIQUE_INDEXES = ("budgets_user_id_category_id_month_uq", "budgets_user_id_month_uq")
EDITABLE_FIELDS = frozenset({"amount", "repeats_monthly", "alert_thresholds"})
_FIRST_MONTH = date(2000, 1, 1)
_LAST_MONTH = date(2100, 12, 1)


def _field_error(field: str, message: str) -> ValidationFailedError:
    return ValidationFailedError(message, errors=[{"field": field, "message": message}])


def _duplicate() -> ConflictError:
    return ConflictError(
        "There is already a budget for this category and month.", code="duplicate_budget"
    )


def parse_month(text: str) -> date:
    """ "2026-11" -> 1 November 2026."""
    month = date(int(text[:4]), int(text[5:7]), 1)
    if not _FIRST_MONTH <= month <= _LAST_MONTH:
        raise _field_error("month", "Choose a month between 2000-01 and 2100-12.")
    return month


def current_month(db: Session, user: User) -> date:
    """This month in the user's time zone."""
    zone = ZoneInfo(user_service.get_profile(db, user).time_zone)
    today = datetime.now(UTC).astimezone(zone).date()
    return today.replace(day=1)


def _status(spent: Decimal, amount: Decimal, thresholds: list[int]) -> tuple[str, BudgetStatus]:
    percent = (spent * 100 / amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if spent > amount:
        return str(percent), "exceeded"
    if percent >= min(thresholds):
        return str(percent), "warning"
    return str(percent), "ok"


class _Month:
    """Everything needed to compute the status of one month's budgets."""

    def __init__(self, db: Session, user_id: uuid.UUID, month: date) -> None:
        self.categories = {c.id: c for c in repo.categories_for_user(db, user_id)}
        self.totals = repo.expense_totals_by_category(db, user_id, month)

    def spent(self, category_id: uuid.UUID | None) -> Decimal:
        if category_id is None:
            return sum(self.totals.values(), Decimal(0))
        family = {category_id} | {
            c.id for c in self.categories.values() if c.parent_id == category_id
        }
        return sum((self.totals.get(cid, Decimal(0)) for cid in family), Decimal(0))

    def read(self, budget: Budget) -> BudgetRead:
        spent = self.spent(budget.category_id)
        percent, status = _status(spent, budget.amount, budget.alert_thresholds)
        category: Category | None = (
            self.categories.get(budget.category_id) if budget.category_id else None
        )
        return BudgetRead(
            id=budget.id,
            category=None
            if category is None
            else BudgetCategory(
                id=category.id, name=category.name, icon=category.icon, color=category.color
            ),
            month=budget.month.strftime("%Y-%m"),
            amount=budget.amount,
            repeats_monthly=budget.repeats_monthly,
            alert_thresholds=list(budget.alert_thresholds),
            spent=spent,
            remaining=budget.amount - spent,
            percent_used=percent,
            status=status,
        )


def read(db: Session, user_id: uuid.UUID, budget: Budget) -> BudgetRead:
    return _Month(db, user_id, budget.month).read(budget)


def list_month(db: Session, user_id: uuid.UUID, month: date) -> BudgetMonth:
    repo.carry_forward(db, user_id, month)
    db.commit()
    budgets = repo.list_for_month(db, user_id, month)
    view = _Month(db, user_id, month)
    items = sorted(
        (view.read(b) for b in budgets if b.category_id is not None),
        key=lambda r: r.category.name.lower() if r.category else "",
    )
    overall = next((view.read(b) for b in budgets if b.category_id is None), None)
    return BudgetMonth(month=month.strftime("%Y-%m"), items=items, overall=overall)


def get_budget(db: Session, user_id: uuid.UUID, budget_id: uuid.UUID) -> Budget:
    budget = repo.get(db, user_id, budget_id)
    if budget is None:
        raise NotFoundError("Budget not found.")
    return budget


def _check_category(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
    category = category_repository.get(db, user_id, category_id)
    if category is None:
        raise _field_error("category_id", "Choose one of your categories.")
    if category.kind != "expense":
        raise _field_error("category_id", "Budgets are for expense categories.")
    if category.parent_id is not None:
        raise _field_error(
            "category_id",
            "Choose a main category: its budget includes its sub-categories.",
        )
    if category.is_archived:
        raise _field_error("category_id", "This category is archived.")


def create_budget(
    db: Session,
    user_id: uuid.UUID,
    *,
    category_id: uuid.UUID | None,
    month: date,
    amount: Decimal,
    repeats_monthly: bool,
    alert_thresholds: list[int],
) -> Budget:
    if category_id is not None:
        _check_category(db, user_id, category_id)
    if repo.live_exists(db, user_id, category_id, month):
        raise _duplicate()
    budget = Budget(
        user_id=user_id,
        category_id=category_id,
        month=month,
        amount=amount,
        repeats_monthly=repeats_monthly,
        alert_thresholds=alert_thresholds,
    )
    db.add(budget)
    try:
        db.flush()
    except IntegrityError as exc:
        # A simultaneous request created the same budget first (D-19).
        db.rollback()
        if any(name in str(exc.orig) for name in _UNIQUE_INDEXES):
            raise _duplicate() from exc
        raise
    db.commit()
    return budget


def update_budget(
    db: Session, user_id: uuid.UUID, budget_id: uuid.UUID, changes: Mapping[str, object]
) -> Budget:
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:  # the request schema already prevents this; never update other columns
        raise ValueError(f"not editable: {sorted(unknown)}")
    budget = get_budget(db, user_id, budget_id)
    for field, value in changes.items():
        setattr(budget, field, value)
    db.commit()
    return budget


def delete_budget(db: Session, user_id: uuid.UUID, budget_id: uuid.UUID) -> None:
    """Soft delete. The month is not filled in again by carry-forward."""
    budget = get_budget(db, user_id, budget_id)
    budget.deleted_at = datetime.now(UTC)
    db.commit()
