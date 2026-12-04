"""Data access for savings goals and contributions (docs/DATABASE.md §4.9, §4.10).

Every query is scoped to one user, and deleted rows are excluded.
"""

import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import GoalContribution, SavingsGoal


def get(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> SavingsGoal | None:
    return db.scalars(
        select(SavingsGoal).where(
            SavingsGoal.user_id == user_id,
            SavingsGoal.id == goal_id,
            SavingsGoal.deleted_at.is_(None),
        )
    ).one_or_none()


def get_for_update(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> SavingsGoal | None:
    """Like get, and locks the goal's row until the transaction ends, so two simultaneous
    withdrawals are checked one after the other and cannot overdraw the goal together."""
    return db.scalars(
        select(SavingsGoal)
        .where(
            SavingsGoal.user_id == user_id,
            SavingsGoal.id == goal_id,
            SavingsGoal.deleted_at.is_(None),
        )
        .with_for_update()
    ).one_or_none()


def list_for_user(db: Session, user_id: uuid.UUID) -> list[SavingsGoal]:
    """Active goals first, then achieved, paused and cancelled; newest first within each."""
    order = case(
        {"active": 0, "achieved": 1, "paused": 2, "cancelled": 3}, value=SavingsGoal.status
    )
    return list(
        db.scalars(
            select(SavingsGoal)
            .where(SavingsGoal.user_id == user_id, SavingsGoal.deleted_at.is_(None))
            .order_by(order, SavingsGoal.created_at.desc())
        )
    )


def saved_by_goal(
    db: Session, user_id: uuid.UUID, goal_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Decimal]:
    """Sum of live contributions per goal."""
    if not goal_ids:
        return {}
    rows = db.execute(
        select(GoalContribution.goal_id, func.sum(GoalContribution.amount))
        .where(
            GoalContribution.user_id == user_id,
            GoalContribution.goal_id.in_(goal_ids),
            GoalContribution.deleted_at.is_(None),
        )
        .group_by(GoalContribution.goal_id)
    )
    return {row[0]: row[1] for row in rows}


def contributions(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> list[GoalContribution]:
    """Newest first."""
    return list(
        db.scalars(
            select(GoalContribution)
            .where(
                GoalContribution.user_id == user_id,
                GoalContribution.goal_id == goal_id,
                GoalContribution.deleted_at.is_(None),
            )
            .order_by(GoalContribution.contributed_on.desc(), GoalContribution.created_at.desc())
        )
    )


def get_contribution(
    db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, contribution_id: uuid.UUID
) -> GoalContribution | None:
    return db.scalars(
        select(GoalContribution).where(
            GoalContribution.user_id == user_id,
            GoalContribution.goal_id == goal_id,
            GoalContribution.id == contribution_id,
            GoalContribution.deleted_at.is_(None),
        )
    ).one_or_none()
