"""Data access for budgets (docs/DATABASE.md §4.8). Every query is scoped to one user."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from app.models import Budget, Category, Transaction
from app.utils.ids import new_id


def next_month(month: date) -> date:
    return date(month.year + 1, 1, 1) if month.month == 12 else date(month.year, month.month + 1, 1)


def get(db: Session, user_id: uuid.UUID, budget_id: uuid.UUID) -> Budget | None:
    return db.scalars(
        select(Budget).where(
            Budget.user_id == user_id, Budget.id == budget_id, Budget.deleted_at.is_(None)
        )
    ).one_or_none()


def live_exists(
    db: Session, user_id: uuid.UUID, category_id: uuid.UUID | None, month: date
) -> bool:
    """True if a live budget already covers this category (or overall) and month."""
    condition = (
        Budget.category_id.is_(None) if category_id is None else Budget.category_id == category_id
    )
    return (
        db.scalars(
            select(Budget.id)
            .where(
                Budget.user_id == user_id,
                condition,
                Budget.month == month,
                Budget.deleted_at.is_(None),
            )
            .limit(1)
        ).first()
        is not None
    )


def list_for_month(db: Session, user_id: uuid.UUID, month: date) -> list[Budget]:
    return list(
        db.scalars(
            select(Budget).where(
                Budget.user_id == user_id, Budget.month == month, Budget.deleted_at.is_(None)
            )
        )
    )


def carry_forward(db: Session, user_id: uuid.UUID, month: date) -> None:
    """Copy repeating budgets into `month` the first time it is read (D-19).

    For each budget series (a category, or overall), the latest row before `month` decides,
    deleted rows included: a deleted or non-repeating latest row ends the series. A month
    that already has a row for the series, even a deleted one, is left alone, so a budget the
    user deleted does not come back. ON CONFLICT DO NOTHING makes simultaneous first reads
    create one row, not two.
    """
    latest = db.scalars(
        select(Budget)
        .where(Budget.user_id == user_id, Budget.month < month)
        .order_by(Budget.category_id, Budget.month.desc(), Budget.created_at.desc())
        .ext(distinct_on(Budget.category_id))
    ).all()
    present = set(
        db.scalars(
            select(Budget.category_id).where(Budget.user_id == user_id, Budget.month == month)
        )
    )
    for budget in latest:
        if budget.deleted_at is not None or not budget.repeats_monthly:
            continue
        if budget.category_id in present:
            continue
        db.execute(
            insert(Budget)
            .values(
                id=new_id(),
                user_id=user_id,
                category_id=budget.category_id,
                month=month,
                amount=budget.amount,
                repeats_monthly=True,
                alert_thresholds=budget.alert_thresholds,
            )
            .on_conflict_do_nothing()
        )


def expense_totals_by_category(
    db: Session, user_id: uuid.UUID, month: date
) -> dict[uuid.UUID | None, Decimal]:
    """Sum of live expense transactions in the calendar month, per category."""
    rows = db.execute(
        select(Transaction.category_id, func.sum(Transaction.amount))
        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.deleted_at.is_(None),
            Transaction.occurred_on >= month,
            Transaction.occurred_on < next_month(month),
        )
        .group_by(Transaction.category_id)
    )
    return {row[0]: row[1] for row in rows}


def categories_for_user(db: Session, user_id: uuid.UUID) -> list[Category]:
    """All of the user's categories, archived and deleted ones included (for names and roll-ups)."""
    return list(db.scalars(select(Category).where(Category.user_id == user_id)))
