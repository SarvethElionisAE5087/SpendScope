"""Income and expense records (docs/DATABASE.md §4.7, T-203).

Amounts are always positive; `type` gives the direction (docs/DATABASE.md §1). References to
categories and income sources use composite same-owner foreign keys on (user_id, id), so the
database itself rejects a transaction that points at another user's category or income
source (docs/DATABASE.md §3). Rules that depend on other rows, such as an expense's category
being an expense category, are checked by the service (T-204).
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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

# "transfer" is reserved for accounts and transfers (F-42, decision D-17).
TRANSACTION_TYPES = ("income", "expense")
PAYMENT_METHODS = ("cash", "card", "upi", "bank_transfer", "wallet", "other")
# "assistant": a draft from the AI assistant that the user reviewed and saved (F-47, T-522).
TRANSACTION_SOURCES = ("manual", "receipt", "recurring", "import", "assistant")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{value}'" for value in values) + ")"


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # Target of same-owner foreign keys from other tables (receipts, later).
        UniqueConstraint("user_id", "id"),
        # Same-owner references (docs/DATABASE.md §3). A NULL reference skips the check.
        ForeignKeyConstraint(["user_id", "category_id"], ["categories.user_id", "categories.id"]),
        ForeignKeyConstraint(
            ["user_id", "income_source_id"], ["income_sources.user_id", "income_sources.id"]
        ),
        CheckConstraint(_one_of("type", TRANSACTION_TYPES), name="type"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(_one_of("payment_method", PAYMENT_METHODS), name="payment_method"),
        CheckConstraint(_one_of("source", TRANSACTION_SOURCES), name="source"),
        # Every expense has a category; income may have one.
        CheckConstraint("type <> 'expense' OR category_id IS NOT NULL", name="expense_category"),
        # Only income can come from an income source.
        CheckConstraint("type = 'income' OR income_source_id IS NULL", name="income_source"),
        # A client retry with the same key cannot create a second transaction (T-204).
        UniqueConstraint("user_id", "idempotency_key"),
        # A recurring rule creates each occurrence at most once (Phase 2).
        UniqueConstraint("recurring_rule_id", "recurring_occurrence_on"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(10))
    # Always positive; NUMERIC(19,4) (decision D-02).
    amount: Mapped[Decimal]
    # ISO 4217. In the MVP always the user's base currency.
    currency: Mapped[str] = mapped_column(CHAR(3))
    # The user's local calendar date, not a moment in time.
    occurred_on: Mapped[date]
    category_id: Mapped[uuid.UUID | None]
    income_source_id: Mapped[uuid.UUID | None]
    merchant: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(String(500))
    payment_method: Mapped[str | None] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(15), server_default="manual")
    # Set when a recurring rule created the transaction. The foreign key to recurring_rules
    # is added with that table (Phase 2, docs/DATABASE.md §7).
    recurring_rule_id: Mapped[uuid.UUID | None]
    recurring_occurrence_on: Mapped[date | None]
    idempotency_key: Mapped[str | None] = mapped_column(String(64))
    deleted_at: Mapped[datetime | None]


# Indexes for the common queries, ignoring deleted rows (docs/DATABASE.md §4.7).
# Lists newest first, with the ID as a tie-breaker for cursor pagination.
Index(
    "transactions_user_id_occurred_on_id_idx",
    Transaction.user_id,
    Transaction.occurred_on.desc(),
    Transaction.id,
    postgresql_where=Transaction.deleted_at.is_(None),
)
# Budgets and analytics: spending per category over a date range.
Index(
    "transactions_user_id_category_id_occurred_on_idx",
    Transaction.user_id,
    Transaction.category_id,
    Transaction.occurred_on,
    postgresql_where=Transaction.deleted_at.is_(None),
)
# Totals of income or expenses over a date range.
Index(
    "transactions_user_id_type_occurred_on_idx",
    Transaction.user_id,
    Transaction.type,
    Transaction.occurred_on,
    postgresql_where=Transaction.deleted_at.is_(None),
)
