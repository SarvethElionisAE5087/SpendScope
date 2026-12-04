"""The signed-in user's monthly budgets (T-301, docs/API_DOCUMENTATION.md §3.8).

Another user's budget ID answers 404, exactly like one that does not exist.
"""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.budgets import BudgetCreate, BudgetMonth, BudgetRead, BudgetUpdate, MonthText
from app.services import budget_service

router = APIRouter(
    prefix="/budgets",
    tags=["budgets"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("")
def list_budgets(user: CurrentUser, db: DbSession, month: MonthText | None = None) -> BudgetMonth:
    """The month's budgets with spent, remaining and status. Defaults to this month."""
    start = (
        budget_service.parse_month(month)
        if month is not None
        else budget_service.current_month(db, user)
    )
    return budget_service.list_month(db, user.id, start)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_budget(body: BudgetCreate, user: CurrentUser, db: DbSession) -> BudgetRead:
    """One per category (or overall) per month; a second one is `409 duplicate_budget`."""
    budget = budget_service.create_budget(
        db,
        user.id,
        category_id=body.category_id,
        month=budget_service.parse_month(body.month),
        amount=body.amount,
        repeats_monthly=body.repeats_monthly,
        alert_thresholds=body.alert_thresholds,
    )
    return budget_service.read(db, user.id, budget)


@router.get("/{budget_id}")
def get_budget(budget_id: uuid.UUID, user: CurrentUser, db: DbSession) -> BudgetRead:
    return budget_service.read(db, user.id, budget_service.get_budget(db, user.id, budget_id))


@router.patch("/{budget_id}")
def update_budget(
    budget_id: uuid.UUID, body: BudgetUpdate, user: CurrentUser, db: DbSession
) -> BudgetRead:
    """Changes this month only; earlier months keep their amounts (D-19)."""
    budget = budget_service.update_budget(
        db, user.id, budget_id, body.model_dump(exclude_unset=True)
    )
    return budget_service.read(db, user.id, budget)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(budget_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    budget_service.delete_budget(db, user.id, budget_id)
