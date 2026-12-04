"""The signed-in user's savings goals (T-302, docs/API_DOCUMENTATION.md §3.9).

Another user's goal ID answers 404, exactly like one that does not exist.
"""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.goals import (
    ContributionCreate,
    ContributionCreated,
    ContributionList,
    GoalCreate,
    GoalList,
    GoalRead,
    GoalUpdate,
)
from app.services import goal_service

router = APIRouter(
    prefix="/goals",
    tags=["goals"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("")
def list_goals(user: CurrentUser, db: DbSession) -> GoalList:
    """Goals with progress, active ones first."""
    return GoalList(items=goal_service.list_goals(db, user.id))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_goal(body: GoalCreate, user: CurrentUser, db: DbSession) -> GoalRead:
    goal = goal_service.create_goal(db, user, body.model_dump())
    return goal_service.to_read(goal, goal_service.saved(db, user.id, goal))


@router.get("/{goal_id}")
def get_goal(goal_id: uuid.UUID, user: CurrentUser, db: DbSession) -> GoalRead:
    goal = goal_service.get_goal(db, user.id, goal_id)
    return goal_service.to_read(goal, goal_service.saved(db, user.id, goal))


@router.patch("/{goal_id}")
def update_goal(goal_id: uuid.UUID, body: GoalUpdate, user: CurrentUser, db: DbSession) -> GoalRead:
    """Rename, change the target, pause, cancel or reactivate."""
    goal = goal_service.update_goal(db, user.id, goal_id, body.model_dump(exclude_unset=True))
    return goal_service.to_read(goal, goal_service.saved(db, user.id, goal))


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    goal_service.delete_goal(db, user.id, goal_id)


@router.get("/{goal_id}/contributions")
def list_contributions(goal_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ContributionList:
    """Newest first."""
    return ContributionList(items=goal_service.list_contributions(db, user.id, goal_id))


@router.post("/{goal_id}/contributions", status_code=status.HTTP_201_CREATED)
def add_contribution(
    goal_id: uuid.UUID, body: ContributionCreate, user: CurrentUser, db: DbSession
) -> ContributionCreated:
    """Add savings, or a negative amount to withdraw; returns the goal's new progress."""
    return goal_service.add_contribution(
        db,
        user.id,
        goal_id,
        amount=body.amount,
        contributed_on=body.contributed_on,
        note=body.note,
    )


@router.delete("/{goal_id}/contributions/{contribution_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contribution(
    goal_id: uuid.UUID, contribution_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> None:
    """Remove a contribution, for example one entered by mistake."""
    goal_service.delete_contribution(db, user.id, goal_id, contribution_id)
