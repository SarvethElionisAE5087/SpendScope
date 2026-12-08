"""Permanent erasure of rows the user deleted (soft delete) long enough ago (T-409).

Foreign keys between user tables do not cascade, so rows are removed children first, and a
category or income source is removed only once nothing refers to it any more.
"""

from datetime import datetime

from sqlalchemy import delete, exists, select
from sqlalchemy.orm import Session

from app.models import Budget, Category, GoalContribution, IncomeSource, SavingsGoal, Transaction


def _count(db: Session, statement: object) -> int:
    return int(db.execute(statement).rowcount)  # type: ignore[call-overload]


def purge(db: Session, deleted_before: datetime) -> dict[str, int]:
    old = deleted_before
    removed: dict[str, int] = {}
    goals = select(SavingsGoal.id).where(SavingsGoal.deleted_at < old)
    removed["goal_contributions"] = _count(
        db,
        delete(GoalContribution).where(
            (GoalContribution.deleted_at < old) | GoalContribution.goal_id.in_(goals)
        ),
    )
    removed["savings_goals"] = _count(db, delete(SavingsGoal).where(SavingsGoal.deleted_at < old))
    removed["transactions"] = _count(db, delete(Transaction).where(Transaction.deleted_at < old))
    removed["budgets"] = _count(db, delete(Budget).where(Budget.deleted_at < old))

    def unused_category() -> object:
        child = Category.__table__.alias("child")
        return (
            delete(Category)
            .where(Category.deleted_at < old)
            .where(~exists().where(Transaction.category_id == Category.id))
            .where(~exists().where(Budget.category_id == Category.id))
            .where(~exists().where(child.c.parent_id == Category.id))
        )

    # Two passes: sub-categories first, then main categories they no longer hold.
    removed["categories"] = _count(db, unused_category()) + _count(db, unused_category())
    removed["income_sources"] = _count(
        db,
        delete(IncomeSource)
        .where(IncomeSource.deleted_at < old)
        .where(~exists().where(Transaction.income_source_id == IncomeSource.id)),
    )
    return removed
