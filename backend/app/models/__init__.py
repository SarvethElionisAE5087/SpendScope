"""ORM models. Import every model module here so Alembic autogenerate can see it."""

from app.models.assistant import AiConversation, AiMessage, AiUsage
from app.models.base import Base, TimestampMixin
from app.models.budget import Budget
from app.models.category import Category
from app.models.income_source import IncomeSource
from app.models.notification_preferences import NotificationPreferences
from app.models.profile import UserFinancialProfile
from app.models.receipt import Receipt
from app.models.refresh_token import RefreshToken
from app.models.savings_goal import GoalContribution, SavingsGoal
from app.models.transaction import Transaction
from app.models.user import User

__all__ = [
    "AiConversation",
    "AiMessage",
    "AiUsage",
    "Base",
    "Budget",
    "Category",
    "GoalContribution",
    "IncomeSource",
    "NotificationPreferences",
    "Receipt",
    "RefreshToken",
    "SavingsGoal",
    "TimestampMixin",
    "Transaction",
    "User",
    "UserFinancialProfile",
]
