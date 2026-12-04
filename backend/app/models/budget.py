"""Calendar-month budgets (docs/DATABASE.md §4.8, decisions D-18, D-19, T-301).

One row is one category's limit for one calendar month; `category_id` NULL is the overall
monthly budget. "Spent" is never stored: it is computed from transactions when read.
Uniqueness is enforced by two partial unique indexes, so two simultaneous requests cannot
both create a budget for the same category and month.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

DEFAULT_ALERT_THRESHOLDS = (80, 100)


class Budget(TimestampMixin, Base):
    __tablename__ = "budgets"
    __table_args__ = (
        # Same-owner reference (docs/DATABASE.md §3); NULL is the overall budget.
        ForeignKeyConstraint(["user_id", "category_id"], ["categories.user_id", "categories.id"]),
        CheckConstraint("month = date_trunc('month', month)::date", name="month_first_day"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("cardinality(alert_thresholds) BETWEEN 1 AND 5", name="alert_thresholds"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # A top-level expense category (checked by the service), or NULL for the overall budget.
    category_id: Mapped[uuid.UUID | None]
    # The first day of the calendar month.
    month: Mapped[date]
    # The limit for the month; NUMERIC(19,4) (decision D-02).
    amount: Mapped[Decimal]
    # Copied to the next month when that month is first read (D-19).
    repeats_monthly: Mapped[bool] = mapped_column(server_default=true())
    # Percentages of the limit at which the budget shows a warning.
    alert_thresholds: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger), server_default=text("'{80,100}'")
    )
    deleted_at: Mapped[datetime | None]


# At most one live budget per category per month, and one live overall budget per month.
Index(
    "budgets_user_id_category_id_month_uq",
    Budget.user_id,
    Budget.category_id,
    Budget.month,
    unique=True,
    postgresql_where=text("category_id IS NOT NULL AND deleted_at IS NULL"),
)
Index(
    "budgets_user_id_month_uq",
    Budget.user_id,
    Budget.month,
    unique=True,
    postgresql_where=text("category_id IS NULL AND deleted_at IS NULL"),
)
# Reading a month's budgets.
Index(
    "budgets_user_id_month_idx",
    Budget.user_id,
    Budget.month,
    postgresql_where=text("deleted_at IS NULL"),
)
