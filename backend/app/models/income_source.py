"""Where a user's income comes from, such as a salary (docs/DATABASE.md §4.5, T-202).

Everything except the name and kind is optional: SpendScope never requires income figures
(decision D-20). Income transactions can later point at a source (T-203).
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

INCOME_KINDS = ("salary", "freelance", "business", "investment", "rental", "gift", "other")
INCOME_FREQUENCIES = ("weekly", "monthly", "yearly", "irregular")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{value}'" for value in values) + ")"


class IncomeSource(TimestampMixin, Base):
    __tablename__ = "income_sources"
    __table_args__ = (
        # Target of same-owner foreign keys from transactions (docs/DATABASE.md §3).
        UniqueConstraint("user_id", "id"),
        CheckConstraint(_one_of("kind", INCOME_KINDS), name="kind"),
        CheckConstraint(
            _one_of("expected_frequency", INCOME_FREQUENCIES), name="expected_frequency"
        ),
        CheckConstraint("expected_amount > 0", name="expected_amount"),
        CheckConstraint("pay_day BETWEEN 1 AND 31", name="pay_day"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    # Optional expected amount per period, in the user's base currency (NUMERIC(19,4)).
    expected_amount: Mapped[Decimal | None]
    expected_frequency: Mapped[str | None] = mapped_column(String(10))
    # Optional day of the month the income usually arrives (1-31).
    pay_day: Mapped[int | None] = mapped_column(SmallInteger)
    # A source that has ended (an old job, say) stays for history but is inactive.
    is_active: Mapped[bool] = mapped_column(server_default=true())
    deleted_at: Mapped[datetime | None]


# Names are unique per user, ignoring case, among sources that are not deleted.
Index(
    "income_sources_user_id_name_uq",
    IncomeSource.user_id,
    func.lower(IncomeSource.name),
    unique=True,
    postgresql_where=IncomeSource.deleted_at.is_(None),
)
