"""Reports for the signed-in user (T-304, docs/API_DOCUMENTATION.md §3.10a)."""

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.analytics import MonthlySummary
from app.schemas.budgets import MonthText
from app.services import analytics_service, budget_service

router = APIRouter(
    prefix="/reports",
    tags=["reports"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("/monthly/{month}")
def monthly_summary(month: MonthText, user: CurrentUser, db: DbSession) -> MonthlySummary:
    """The month ("2026-11") in review, compared with the month before."""
    return analytics_service.monthly_summary(db, user, budget_service.parse_month(month))
