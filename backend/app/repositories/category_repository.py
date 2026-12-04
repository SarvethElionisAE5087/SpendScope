"""Data access for categories (docs/DATABASE.md §4.6).

Every query is scoped to one user, and deleted categories are excluded (docs/DATABASE.md §3).
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Budget, Category, Transaction


def add_all(db: Session, categories: Sequence[Category]) -> None:
    """Insert the categories in one batch. Raises IntegrityError on a constraint violation."""
    db.add_all(categories)
    db.flush()


def get(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> Category | None:
    """The user's category, or None if it does not exist, is deleted or is someone else's."""
    return db.scalars(
        select(Category).where(
            Category.user_id == user_id,
            Category.id == category_id,
            Category.deleted_at.is_(None),
        )
    ).one_or_none()


def list_for_user(
    db: Session, user_id: uuid.UUID, *, kind: str | None, include_archived: bool
) -> list[Category]:
    """In display order: expense before income, then by sort order and name."""
    query = select(Category).where(Category.user_id == user_id, Category.deleted_at.is_(None))
    if kind is not None:
        query = query.where(Category.kind == kind)
    if not include_archived:
        query = query.where(Category.is_archived.is_(False))
    return list(
        db.scalars(query.order_by(Category.kind, Category.sort_order, func.lower(Category.name)))
    )


def name_taken(
    db: Session, user_id: uuid.UUID, kind: str, name: str, *, exclude_id: uuid.UUID | None = None
) -> bool:
    """True if another live category of this kind has the name, ignoring case."""
    query = select(Category.id).where(
        Category.user_id == user_id,
        Category.kind == kind,
        func.lower(Category.name) == name.lower(),
        Category.deleted_at.is_(None),
    )
    if exclude_id is not None:
        query = query.where(Category.id != exclude_id)
    return db.scalars(query.limit(1)).first() is not None


def next_sort_order(db: Session, user_id: uuid.UUID, kind: str) -> int:
    """One more than the largest sort order of the kind, so a new category goes last."""
    largest: int | None = db.scalar(
        select(func.max(Category.sort_order)).where(
            Category.user_id == user_id, Category.kind == kind, Category.deleted_at.is_(None)
        )
    )
    return 0 if largest is None else largest + 1


def has_live_children(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> bool:
    return (
        db.scalars(
            select(Category.id)
            .where(
                Category.user_id == user_id,
                Category.parent_id == category_id,
                Category.deleted_at.is_(None),
            )
            .limit(1)
        ).first()
        is not None
    )


def has_live_transactions(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> bool:
    return (
        db.scalars(
            select(Transaction.id)
            .where(
                Transaction.user_id == user_id,
                Transaction.category_id == category_id,
                Transaction.deleted_at.is_(None),
            )
            .limit(1)
        ).first()
        is not None
    )


def has_live_budgets(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> bool:
    return (
        db.scalars(
            select(Budget.id)
            .where(
                Budget.user_id == user_id,
                Budget.category_id == category_id,
                Budget.deleted_at.is_(None),
            )
            .limit(1)
        ).first()
        is not None
    )
