"""Version 1 of the SpendScope API. Feature routers are included here."""

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    assistant,
    auth,
    budgets,
    categories,
    goals,
    health,
    income_sources,
    receipts,
    reports,
    transactions,
    users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(income_sources.router)
api_router.include_router(transactions.router)
api_router.include_router(budgets.router)
api_router.include_router(goals.router)
api_router.include_router(analytics.router)
api_router.include_router(reports.router)
api_router.include_router(receipts.router)
api_router.include_router(assistant.router)
