"""The signed-in user's dashboard and analytics (T-303, docs/API_DOCUMENTATION.md §3.10).

Read-only, computed from the user's own live data on every request.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.analytics import Dashboard, SpendingByCategory, Trend
from app.schemas.budgets import MonthText
from app.services import analytics_service, budget_service

router = APIRouter(
    prefix="/analytics",
    tags=["analytics"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: DbSession, month: MonthText | None = None) -> Dashboard:
    """Totals, spending by category, budget status counts, goals and recent transactions."""
    start = (
        budget_service.parse_month(month)
        if month is not None
        else budget_service.current_month(db, user)
    )
    return analytics_service.dashboard(db, user, start)


@router.get("/spending-by-category")
def spending_by_category(
    user: CurrentUser,
    db: DbSession,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
) -> SpendingByCategory:
    """Spending per main category; defaults to the current month."""
    return analytics_service.spending_by_category(db, user, date_from, date_to)


@router.get("/trend")
def trend(user: CurrentUser, db: DbSession, months: int = 6) -> Trend:
    """Income and expenses for each of the last `months` months (1 to 24), oldest first."""
    return analytics_service.trend(db, user, months)
