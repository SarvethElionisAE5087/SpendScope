"""Savings goals and contributions (docs/DATABASE.md §4.9, §4.10, T-302, decision D-17).

Contributions are kept apart from transactions, so saving does not count as spending in the
analytics. Progress is computed: the sum of a goal's live contributions (a negative
contribution is a withdrawal).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

GOAL_STATUSES = ("active", "achieved", "paused", "cancelled")


class SavingsGoal(TimestampMixin, Base):
    __tablename__ = "savings_goals"
    __table_args__ = (
        # Target of the same-owner foreign key from contributions (docs/DATABASE.md §3).
        UniqueConstraint("user_id", "id"),
        CheckConstraint("target_amount > 0", name="target_amount"),
        CheckConstraint(
            "status IN (" + ", ".join(f"'{s}'" for s in GOAL_STATUSES) + ")", name="status"
        ),
        CheckConstraint("color ~ '^#[0-9A-F]{6}$'", name="color"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    target_amount: Mapped[Decimal]
    # The user's base currency when the goal was created.
    currency: Mapped[str] = mapped_column(CHAR(3))
    target_date: Mapped[date | None]
    icon: Mapped[str | None] = mapped_column(String(40))
    color: Mapped[str | None] = mapped_column(CHAR(7))
    status: Mapped[str] = mapped_column(String(10), server_default="active")
    # When the saved amount first reached the target.
    achieved_at: Mapped[datetime | None]
    deleted_at: Mapped[datetime | None]


class GoalContribution(TimestampMixin, Base):
    __tablename__ = "goal_contributions"
    __table_args__ = (
        # The goal must belong to the same user (docs/DATABASE.md §3).
        ForeignKeyConstraint(["user_id", "goal_id"], ["savings_goals.user_id", "savings_goals.id"]),
        # Negative is a withdrawal; zero means nothing.
        CheckConstraint("amount <> 0", name="amount"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    # Denormalised so every query can filter by owner directly (docs/DATABASE.md §3).
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    goal_id: Mapped[uuid.UUID]
    amount: Mapped[Decimal]
    contributed_on: Mapped[date]
    note: Mapped[str | None] = mapped_column(String(200))
    deleted_at: Mapped[datetime | None]


# A goal's contributions, newest first, and its progress sum.
Index(
    "goal_contributions_user_id_goal_id_contributed_on_idx",
    GoalContribution.user_id,
    GoalContribution.goal_id,
    GoalContribution.contributed_on,
    postgresql_where=text("deleted_at IS NULL"),
)
