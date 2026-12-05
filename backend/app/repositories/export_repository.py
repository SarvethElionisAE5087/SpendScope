"""Reads for the CSV export (T-401) and the full data export (T-402). Scoped to one user."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Table, and_, delete, select
from sqlalchemy.orm import Session

from app.models import Base, Category, IncomeSource, Transaction, User


def transactions_with_names(
    db: Session, user_id: uuid.UUID, start: date, end: date
) -> list[tuple[Transaction, str | None, str | None]]:
    """Live transactions with `start <= occurred_on < end`, oldest first, with the names of
    their category and income source."""
    rows = db.execute(
        select(Transaction, Category.name, IncomeSource.name)
        .outerjoin(
            Category,
            and_(Category.user_id == Transaction.user_id, Category.id == Transaction.category_id),
        )
        .outerjoin(
            IncomeSource,
            and_(
                IncomeSource.user_id == Transaction.user_id,
                IncomeSource.id == Transaction.income_source_id,
            ),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
            Transaction.occurred_on >= start,
            Transaction.occurred_on < end,
        )
        .order_by(Transaction.occurred_on, Transaction.created_at)
    )
    return [(row[0], row[1], row[2]) for row in rows]


def owned_tables() -> list[Table]:
    """Every table whose rows belong to a user (they have a `user_id` column)."""
    return [table for table in Base.metadata.sorted_tables if "user_id" in table.c]


def rows(db: Session, table: Table, user_id: uuid.UUID) -> list[dict[str, Any]]:
    key = table.c.id if table.name == User.__tablename__ else table.c.user_id
    return [dict(row._mapping) for row in db.execute(select(table).where(key == user_id))]


def users_due_for_purge(db: Session, requested_before: datetime) -> list[uuid.UUID]:
    return list(db.scalars(select(User.id).where(User.deletion_requested_at < requested_before)))


def delete_user(db: Session, user_id: uuid.UUID) -> None:
    """Hard delete; `ON DELETE CASCADE` removes everything the user owns (DATABASE.md §1)."""
    db.execute(delete(User).where(User.id == user_id))
