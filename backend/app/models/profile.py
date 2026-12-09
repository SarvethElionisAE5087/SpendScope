"""Personal financial profile, one per user (docs/DATABASE.md §4.2).

Every personal field is optional (decision D-20): registration collects none of them, and
the profile holds no income figure. Currency, time zone and locale default to the India
market (decision D-15) and the user can change them during onboarding.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CHAR, CheckConstraint, ForeignKey, SmallInteger, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

DEFAULT_CURRENCY = "INR"
DEFAULT_TIME_ZONE = "Asia/Kolkata"
DEFAULT_LOCALE = "en-IN"
EMPLOYMENT_TYPES = ("salaried", "self_employed", "student", "retired", "other")


class UserFinancialProfile(TimestampMixin, Base):
    __tablename__ = "user_financial_profiles"
    __table_args__ = (
        CheckConstraint(
            "employment_type IN (" + ", ".join(f"'{value}'" for value in EMPLOYMENT_TYPES) + ")",
            name="employment_type",
        ),
        CheckConstraint("household_size BETWEEN 1 AND 50", name="household_size"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    base_currency: Mapped[str] = mapped_column(CHAR(3), server_default=DEFAULT_CURRENCY)
    time_zone: Mapped[str] = mapped_column(String(64), server_default=DEFAULT_TIME_ZONE)
    locale: Mapped[str] = mapped_column(String(16), server_default=DEFAULT_LOCALE)
    first_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    date_of_birth: Mapped[date | None]
    country_code: Mapped[str | None] = mapped_column(CHAR(2))
    occupation: Mapped[str | None] = mapped_column(String(100))
    employment_type: Mapped[str | None] = mapped_column(String(20))
    household_size: Mapped[int | None] = mapped_column(SmallInteger)
    dependents: Mapped[int | None] = mapped_column(SmallInteger)
    # Free text, at most 1000 characters (validated by the API).
    financial_goals_note: Mapped[str | None] = mapped_column(Text)
    # The AI assistant is opt-in (docs/SECURITY.md §10). The version is the AI consent text
    # the user agreed to (app/core/legal.py); all three are cleared when they turn it off.
    ai_assistant_enabled: Mapped[bool] = mapped_column(server_default=false())
    ai_consent_at: Mapped[datetime | None]
    ai_consent_version: Mapped[str | None] = mapped_column(String(20))
