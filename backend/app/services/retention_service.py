"""Erase deleted items for good after 30 days (Privacy Notice §6, DPDP Act 2023 §12)."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.repositories import retention_repository

logger = logging.getLogger(__name__)

# How long a deleted transaction, budget, goal, contribution, category or income source is
# kept (hidden) before it is erased.
DELETED_ITEM_RETENTION = timedelta(days=30)


def purge_deleted_items(db: Session, now: datetime | None = None) -> dict[str, int]:
    cutoff = (now or datetime.now(UTC)) - DELETED_ITEM_RETENTION
    removed = retention_repository.purge(db, cutoff)
    db.commit()
    logger.info("Deleted items purged", extra={"removed": removed})
    return removed
