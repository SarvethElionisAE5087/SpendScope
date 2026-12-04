"""Data access for transactions (docs/DATABASE.md §4.7).

Every query is scoped to one user. Lists use the index (user_id, occurred_on DESC, id):
newest date first, then the order transactions were added within a day.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import Category, IncomeSource, Transaction


@dataclass(frozen=True)
class TransactionFilters:
    date_from: date | None = None
    date_to: date | None = None
    type: str | None = None
    # Includes the category's sub-categories (one level, decision D-25).
    category_id: uuid.UUID | None = None
    income_source_id: uuid.UUID | None = None
    # Case-insensitive search in merchant and note.
    text: str | None = None
    min_amount: Decimal | None = None
    max_amount: Decimal | None = None


@dataclass(frozen=True)
class Position:
    """Where a page ended: the last transaction's date and ID."""

    occurred_on: date
    id: uuid.UUID


def get(db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction | None:
    """The user's live transaction, or None (missing, deleted or someone else's)."""
    return db.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.id == transaction_id,
            Transaction.deleted_at.is_(None),
        )
    ).one_or_none()


def get_by_idempotency_key(db: Session, user_id: uuid.UUID, key: str) -> Transaction | None:
    """Includes deleted transactions: a key stays used once it has created one."""
    return db.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id, Transaction.idempotency_key == key
        )
    ).one_or_none()


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _conditions(user_id: uuid.UUID, filters: TransactionFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [
        Transaction.user_id == user_id,
        Transaction.deleted_at.is_(None),
    ]
    if filters.date_from is not None:
        conditions.append(Transaction.occurred_on >= filters.date_from)
    if filters.date_to is not None:
        conditions.append(Transaction.occurred_on <= filters.date_to)
    if filters.type is not None:
        conditions.append(Transaction.type == filters.type)
    if filters.category_id is not None:
        family = select(Category.id).where(
            Category.user_id == user_id,
            or_(Category.id == filters.category_id, Category.parent_id == filters.category_id),
        )
        conditions.append(Transaction.category_id.in_(family))
    if filters.income_source_id is not None:
        conditions.append(Transaction.income_source_id == filters.income_source_id)
    if filters.text is not None:
        pattern = f"%{_escape_like(filters.text)}%"
        conditions.append(
            or_(
                Transaction.merchant.ilike(pattern, escape="\\"),
                Transaction.note.ilike(pattern, escape="\\"),
            )
        )
    if filters.min_amount is not None:
        conditions.append(Transaction.amount >= filters.min_amount)
    if filters.max_amount is not None:
        conditions.append(Transaction.amount <= filters.max_amount)
    return conditions


def list_page(
    db: Session,
    user_id: uuid.UUID,
    filters: TransactionFilters,
    *,
    after: Position | None,
    limit: int,
) -> list[Transaction]:
    """Up to `limit` transactions after `after`, newest date first."""
    conditions = _conditions(user_id, filters)
    if after is not None:
        conditions.append(
            or_(
                Transaction.occurred_on < after.occurred_on,
                and_(Transaction.occurred_on == after.occurred_on, Transaction.id > after.id),
            )
        )
    return list(
        db.scalars(
            select(Transaction)
            .where(*conditions)
            .order_by(Transaction.occurred_on.desc(), Transaction.id)
            .limit(limit)
        )
    )


def totals(db: Session, user_id: uuid.UUID, filters: TransactionFilters) -> dict[str, Decimal]:
    """Sum of amounts per type over everything matching the filters."""
    rows = db.execute(
        select(Transaction.type, func.sum(Transaction.amount))
        .where(*_conditions(user_id, filters))
        .group_by(Transaction.type)
    )
    return {row[0]: row[1] for row in rows}


def categories_by_id(
    db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Category]:
    """The user's categories with these IDs, including archived and deleted ones."""
    if not ids:
        return {}
    found = db.scalars(select(Category).where(Category.user_id == user_id, Category.id.in_(ids)))
    return {category.id: category for category in found}


def income_sources_by_id(
    db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, IncomeSource]:
    """The user's income sources with these IDs, including inactive and deleted ones."""
    if not ids:
        return {}
    found = db.scalars(
        select(IncomeSource).where(IncomeSource.user_id == user_id, IncomeSource.id.in_(ids))
    )
    return {source.id: source for source in found}
