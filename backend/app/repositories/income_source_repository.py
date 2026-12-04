"""Data access for income sources (docs/DATABASE.md §4.5).

Every query is scoped to one user, and deleted sources are excluded (docs/DATABASE.md §3).
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import IncomeSource


def get(db: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> IncomeSource | None:
    """The user's income source, or None if it does not exist, is deleted or is not theirs."""
    return db.scalars(
        select(IncomeSource).where(
            IncomeSource.user_id == user_id,
            IncomeSource.id == source_id,
            IncomeSource.deleted_at.is_(None),
        )
    ).one_or_none()


def list_for_user(db: Session, user_id: uuid.UUID) -> list[IncomeSource]:
    """Active sources first, then by name."""
    return list(
        db.scalars(
            select(IncomeSource)
            .where(IncomeSource.user_id == user_id, IncomeSource.deleted_at.is_(None))
            .order_by(IncomeSource.is_active.desc(), func.lower(IncomeSource.name))
        )
    )


def name_taken(
    db: Session, user_id: uuid.UUID, name: str, *, exclude_id: uuid.UUID | None = None
) -> bool:
    """True if another live source of the user has the name, ignoring case."""
    query = select(IncomeSource.id).where(
        IncomeSource.user_id == user_id,
        func.lower(IncomeSource.name) == name.lower(),
        IncomeSource.deleted_at.is_(None),
    )
    if exclude_id is not None:
        query = query.where(IncomeSource.id != exclude_id)
    return db.scalars(query.limit(1)).first() is not None
