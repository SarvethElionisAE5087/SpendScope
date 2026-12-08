"""Erase deleted items for good after 30 days (Privacy Notice §6, DPDP Act 2023 §12)."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.integrations.storage import FileStore
from app.repositories import receipt_repository, retention_repository
from app.services import receipt_service

logger = logging.getLogger(__name__)

# How long a deleted transaction, budget, goal, contribution, category or income source is
# kept (hidden) before it is erased.
DELETED_ITEM_RETENTION = timedelta(days=30)


def purge_deleted_items(
    db: Session, now: datetime | None = None, store: FileStore | None = None
) -> dict[str, int]:
    cutoff = (now or datetime.now(UTC)) - DELETED_ITEM_RETENTION
    # An erased transaction takes its receipt and image with it.
    receipt_keys = receipt_repository.delete_for_transactions_deleted_before(db, cutoff)
    removed = {"receipts": len(receipt_keys), **retention_repository.purge(db, cutoff)}
    db.commit()
    receipt_service.delete_files(receipt_keys, store)
    logger.info("Deleted items purged", extra={"removed": removed})
    return removed
