"""Read-only sums over a user's live transactions (T-303). Every query is scoped to one user.

Periods are half-open: `start <= occurred_on < end`.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models import GoalContribution, SavingsGoal, Transaction


def _in_period(user_id: uuid.UUID, start: date, end: date) -> list[ColumnElement[bool]]:
    return [
        Transaction.user_id == user_id,
        Transaction.deleted_at.is_(None),
        Transaction.occurred_on >= start,
        Transaction.occurred_on < end,
    ]


def totals_by_type(db: Session, user_id: uuid.UUID, start: date, end: date) -> dict[str, Decimal]:
    rows = db.execute(
        select(Transaction.type, func.sum(Transaction.amount))
        .where(*_in_period(user_id, start, end))
        .group_by(Transaction.type)
    )
    return {row[0]: row[1] for row in rows}


def expense_by_category(
    db: Session, user_id: uuid.UUID, start: date, end: date
) -> dict[uuid.UUID | None, Decimal]:
    rows = db.execute(
        select(Transaction.category_id, func.sum(Transaction.amount))
        .where(*_in_period(user_id, start, end), Transaction.type == "expense")
        .group_by(Transaction.category_id)
    )
    return {row[0]: row[1] for row in rows}


def monthly_totals(
    db: Session, user_id: uuid.UUID, start: date, end: date
) -> dict[tuple[date, str], Decimal]:
    """Sum per (first day of month, type)."""
    month = func.date_trunc("month", Transaction.occurred_on)
    rows = db.execute(
        select(month, Transaction.type, func.sum(Transaction.amount))
        .where(*_in_period(user_id, start, end))
        .group_by(month, Transaction.type)
    )
    return {(row[0].date(), row[1]): row[2] for row in rows}


def recent(db: Session, user_id: uuid.UUID, limit: int) -> list[Transaction]:
    """The latest transactions by date, most recently added first within a day."""
    return list(
        db.scalars(
            select(Transaction)
            .where(Transaction.user_id == user_id, Transaction.deleted_at.is_(None))
            .order_by(Transaction.occurred_on.desc(), Transaction.created_at.desc())
            .limit(limit)
        )
    )


def count_in_period(db: Session, user_id: uuid.UUID, start: date, end: date) -> int:
    return db.scalar(select(func.count()).where(*_in_period(user_id, start, end))) or 0


def largest_expenses(
    db: Session, user_id: uuid.UUID, start: date, end: date, limit: int
) -> list[Transaction]:
    return list(
        db.scalars(
            select(Transaction)
            .where(*_in_period(user_id, start, end), Transaction.type == "expense")
            .order_by(Transaction.amount.desc(), Transaction.occurred_on.desc())
            .limit(limit)
        )
    )


def contributions_total(db: Session, user_id: uuid.UUID, start: date, end: date) -> Decimal:
    """Net money put into the user's live goals, by contribution date."""
    total = db.scalar(
        select(func.sum(GoalContribution.amount))
        .join(
            SavingsGoal,
            (SavingsGoal.user_id == GoalContribution.user_id)
            & (SavingsGoal.id == GoalContribution.goal_id),
        )
        .where(
            GoalContribution.user_id == user_id,
            GoalContribution.deleted_at.is_(None),
            SavingsGoal.deleted_at.is_(None),
            GoalContribution.contributed_on >= start,
            GoalContribution.contributed_on < end,
        )
    )
    return total if total is not None else Decimal(0)
