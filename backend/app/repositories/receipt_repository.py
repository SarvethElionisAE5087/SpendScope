"""Data access for receipts (docs/DATABASE.md §4.12). Every query is scoped to one user,
except the purge, which runs for everyone."""

import uuid
from collections.abc import Sequence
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


def ids_by_transaction(
    db: Session, user_id: uuid.UUID, transaction_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, uuid.UUID]:
    """Transaction ID -> ID of its receipt, for the transactions that have one."""
    if not transaction_ids:
        return {}
    rows = db.execute(
        select(Receipt.transaction_id, Receipt.id).where(
            Receipt.user_id == user_id, Receipt.transaction_id.in_(transaction_ids)
        )
    )
    return {transaction_id: receipt_id for transaction_id, receipt_id in rows if transaction_id}


def other_with_upi_reference(
    db: Session, user_id: uuid.UUID, upi_reference: str, receipt_id: uuid.UUID
) -> uuid.UUID | None:
    """Another of the user's receipts for the same UPI payment (same UTR), if any."""
    return db.scalars(
        select(Receipt.id)
        .where(
            Receipt.user_id == user_id,
            Receipt.upi_reference == upi_reference,
            Receipt.id != receipt_id,
        )
        .order_by(Receipt.created_at)
        .limit(1)
    ).one_or_none()


def get_for_update(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> Receipt | None:
    """Like get, and locks the row until the transaction ends, so a receipt cannot be
    confirmed twice at the same moment."""
    return db.scalars(
        select(Receipt)
        .where(Receipt.user_id == user_id, Receipt.id == receipt_id)
        .with_for_update()
    ).one_or_none()


def delete_for_transactions_deleted_before(db: Session, deleted_before: datetime) -> list[str]:
    """Delete the receipts of transactions about to be erased; return their storage keys.

    Run before the transactions themselves are erased, which the foreign key requires.
    """
    purged = select(Transaction.id).where(Transaction.deleted_at < deleted_before)
    keys = db.scalars(
        delete(Receipt).where(Receipt.transaction_id.in_(purged)).returning(Receipt.storage_key)
    )
    return list(keys)
