"""Data access for categories (docs/DATABASE.md §4.6)."""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.models import Category


def add_all(db: Session, categories: Sequence[Category]) -> None:
    """Insert the categories in one batch. Raises IntegrityError on a constraint violation."""
    db.add_all(categories)
    db.flush()
