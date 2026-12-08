"""Data access for receipts (docs/DATABASE.md §4.12). Every query is scoped to one user,
except the purge, which runs for everyone."""

import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Receipt, Transaction


def get(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> Receipt | None:
    return db.scalars(
        select(Receipt).where(Receipt.user_id == user_id, Receipt.id == receipt_id)
    ).one_or_none()


def get_by_sha256(db: Session, user_id: uuid.UUID, sha256: str) -> Receipt | None:
    return db.scalars(
        select(Receipt).where(Receipt.user_id == user_id, Receipt.sha256 == sha256)
    ).one_or_none()


def list_for_user(db: Session, user_id: uuid.UUID, limit: int) -> list[Receipt]:
    """Newest first."""
    return list(
        db.scalars(
            select(Receipt)
            .where(Receipt.user_id == user_id)
            .order_by(Receipt.created_at.desc(), Receipt.id.desc())
            .limit(limit)
        )
    )


def delete_for_transactions_deleted_before(db: Session, deleted_before: datetime) -> list[str]:
    """Delete the receipts of transactions about to be erased; return their storage keys.

    Run before the transactions themselves are erased, which the foreign key requires.
    """
    purged = select(Transaction.id).where(Transaction.deleted_at < deleted_before)
    keys = db.scalars(
        delete(Receipt).where(Receipt.transaction_id.in_(purged)).returning(Receipt.storage_key)
    )
    return list(keys)
