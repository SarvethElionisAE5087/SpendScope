"""The signed-in user's income sources (T-202, docs/DATABASE.md §4.5).

Deleting a source soft-deletes it (docs/DATABASE.md §1), so income transactions that point
at it keep their history once transactions exist (T-203).
"""

import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import IncomeSource
from app.repositories import income_source_repository

_NAME_UNIQUE_INDEX = "income_sources_user_id_name_uq"

# Fields an update may change.
EDITABLE_FIELDS = frozenset(
    {"name", "kind", "expected_amount", "expected_frequency", "pay_day", "is_active"}
)


def _not_found() -> NotFoundError:
    # Also for other users' sources, so their IDs reveal nothing (docs/DATABASE.md §3).
    return NotFoundError("Income source not found.")


def _duplicate_name() -> ConflictError:
    return ConflictError(
        "You already have an income source with this name.", code="duplicate_income_source"
    )


def _flush_or_duplicate(db: Session) -> None:
    """Write pending changes; a name clash found by the database becomes a 409."""
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if _NAME_UNIQUE_INDEX in str(exc.orig):
            raise _duplicate_name() from exc
        raise


def get_source(db: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> IncomeSource:
    source = income_source_repository.get(db, user_id, source_id)
    if source is None:
        raise _not_found()
    return source


def list_sources(db: Session, user_id: uuid.UUID) -> list[IncomeSource]:
    return income_source_repository.list_for_user(db, user_id)


def create_source(
    db: Session,
    user_id: uuid.UUID,
    *,
    name: str,
    kind: str,
    expected_amount: Decimal | None,
    expected_frequency: str | None,
    pay_day: int | None,
) -> IncomeSource:
    if income_source_repository.name_taken(db, user_id, name):
        raise _duplicate_name()
    source = IncomeSource(
        user_id=user_id,
        name=name,
        kind=kind,
        expected_amount=expected_amount,
        expected_frequency=expected_frequency,
        pay_day=pay_day,
    )
    db.add(source)
    _flush_or_duplicate(db)
    db.commit()
    return source


def update_source(
    db: Session, user_id: uuid.UUID, source_id: uuid.UUID, changes: Mapping[str, object]
) -> IncomeSource:
    """Apply the given fields only; None clears the amount, frequency or pay day."""
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:  # the request schema already prevents this; never update other columns
        raise ValueError(f"not editable: {sorted(unknown)}")
    source = get_source(db, user_id, source_id)
    new_name = changes.get("name")
    if isinstance(new_name, str) and income_source_repository.name_taken(
        db, user_id, new_name, exclude_id=source.id
    ):
        raise _duplicate_name()
    for field, value in changes.items():
        setattr(source, field, value)
    _flush_or_duplicate(db)
    db.commit()
    return source


def delete_source(db: Session, user_id: uuid.UUID, source_id: uuid.UUID) -> None:
    """Soft-delete; the name becomes free for a new source."""
    source = get_source(db, user_id, source_id)
    source.deleted_at = datetime.now(UTC)
    db.commit()
