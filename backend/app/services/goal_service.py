"""Savings goals and contributions (T-302, docs/DATABASE.md §4.9, §4.10, decision D-17).

- Progress is the sum of the goal's live contributions; a negative contribution is a
  withdrawal and cannot take the saved total below zero.
- Reaching the target marks an active goal `achieved` (with `achieved_at`); dropping below
  it again, or raising the target above the saved amount, makes it `active` again.
- The user can pause, cancel or reactivate a goal; a cancelled goal takes no contributions.
"""

import uuid
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationFailedError
from app.models import GoalContribution, SavingsGoal, User
from app.repositories import goal_repository as repo
from app.schemas.goals import ContributionCreated, ContributionRead, GoalProgress, GoalRead
from app.services import user_service

EDITABLE_FIELDS = frozenset({"name", "target_amount", "target_date", "icon", "color", "status"})


def _field_error(field: str, message: str) -> ValidationFailedError:
    return ValidationFailedError(message, errors=[{"field": field, "message": message}])


def percent_of(saved: Decimal, target: Decimal) -> str:
    return str((saved * 100 / target).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _settle_status(goal: SavingsGoal, saved: Decimal) -> None:
    """Achieved exactly while the target is reached (paused and cancelled goals keep theirs)."""
    if goal.status == "active" and saved >= goal.target_amount:
        goal.status = "achieved"
        goal.achieved_at = datetime.now(UTC)
    elif goal.status == "achieved" and saved < goal.target_amount:
        goal.status = "active"
        goal.achieved_at = None


def to_read(goal: SavingsGoal, saved: Decimal) -> GoalRead:
    return GoalRead(
        id=goal.id,
        name=goal.name,
        target_amount=goal.target_amount,
        currency=goal.currency,
        target_date=goal.target_date,
        icon=goal.icon,
        color=goal.color,
        status=goal.status,
        achieved_at=goal.achieved_at,
        saved=saved,
        remaining=max(goal.target_amount - saved, Decimal(0)),
        percent=percent_of(saved, goal.target_amount),
    )


def saved(db: Session, user_id: uuid.UUID, goal: SavingsGoal) -> Decimal:
    return repo.saved_by_goal(db, user_id, [goal.id]).get(goal.id, Decimal(0))


def list_goals(db: Session, user_id: uuid.UUID) -> list[GoalRead]:
    goals = repo.list_for_user(db, user_id)
    sums = repo.saved_by_goal(db, user_id, [g.id for g in goals])
    return [to_read(g, sums.get(g.id, Decimal(0))) for g in goals]


def get_goal(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> SavingsGoal:
    goal = repo.get(db, user_id, goal_id)
    if goal is None:
        raise NotFoundError("Goal not found.")
    return goal


def create_goal(db: Session, user: User, fields: Mapping[str, object]) -> SavingsGoal:
    goal = SavingsGoal(
        user_id=user.id,
        currency=user_service.get_profile(db, user).base_currency,
        status="active",
        **{
            name: fields.get(name)
            for name in ("name", "target_amount", "target_date", "icon", "color")
        },
    )
    db.add(goal)
    db.commit()
    return goal


def update_goal(
    db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, changes: Mapping[str, object]
) -> SavingsGoal:
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:  # the request schema already prevents this; never update other columns
        raise ValueError(f"not editable: {sorted(unknown)}")
    goal = get_goal(db, user_id, goal_id)
    for field, value in changes.items():
        setattr(goal, field, value)
    if changes.get("status") == "active":
        goal.achieved_at = None
    _settle_status(goal, saved(db, user_id, goal))
    db.commit()
    return goal


def delete_goal(db: Session, user_id: uuid.UUID, goal_id: uuid.UUID) -> None:
    goal = get_goal(db, user_id, goal_id)
    goal.deleted_at = datetime.now(UTC)
    db.commit()


def list_contributions(
    db: Session, user_id: uuid.UUID, goal_id: uuid.UUID
) -> list[ContributionRead]:
    goal = get_goal(db, user_id, goal_id)
    return [
        ContributionRead(
            id=c.id, goal_id=goal.id, amount=c.amount, contributed_on=c.contributed_on, note=c.note
        )
        for c in repo.contributions(db, user_id, goal.id)
    ]


def add_contribution(
    db: Session,
    user_id: uuid.UUID,
    goal_id: uuid.UUID,
    *,
    amount: Decimal,
    contributed_on: date,
    note: str | None,
) -> ContributionCreated:
    goal = repo.get_for_update(db, user_id, goal_id)
    if goal is None:
        raise NotFoundError("Goal not found.")
    if goal.status == "cancelled":
        raise _field_error("goal_id", "This goal is cancelled. Reactivate it to add savings.")
    if contributed_on > datetime.now(UTC).date() + timedelta(days=1):
        raise _field_error("contributed_on", "The date cannot be in the future.")
    current = saved(db, user_id, goal)
    if current + amount < 0:
        raise _field_error(
            "amount", "A withdrawal cannot be larger than the amount saved for this goal."
        )
    contribution = GoalContribution(
        user_id=user_id, goal_id=goal.id, amount=amount, contributed_on=contributed_on, note=note
    )
    db.add(contribution)
    _settle_status(goal, current + amount)
    db.commit()
    total = current + amount
    return ContributionCreated(
        id=contribution.id,
        goal_id=goal.id,
        amount=contribution.amount,
        contributed_on=contribution.contributed_on,
        note=contribution.note,
        goal_progress=GoalProgress(
            saved=total,
            target=goal.target_amount,
            percent=percent_of(total, goal.target_amount),
            status=goal.status,
        ),
    )


def delete_contribution(
    db: Session, user_id: uuid.UUID, goal_id: uuid.UUID, contribution_id: uuid.UUID
) -> None:
    """Soft delete. Removing a deposit cannot leave the saved total below zero."""
    goal = repo.get_for_update(db, user_id, goal_id)
    contribution = repo.get_contribution(db, user_id, goal.id, contribution_id) if goal else None
    if goal is None or contribution is None:
        raise NotFoundError("Contribution not found.")
    remaining = saved(db, user_id, goal) - contribution.amount
    if remaining < 0:
        raise _field_error(
            "contribution_id",
            "Removing this would leave the goal below zero. Remove the later withdrawals first.",
        )
    contribution.deleted_at = datetime.now(UTC)
    _settle_status(goal, remaining)
    db.commit()
