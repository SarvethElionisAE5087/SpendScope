"""Accepting a new version of the terms and privacy notice (T-407, DPDP Act 2023 §6)."""

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import ValidationFailedError
from app.core.legal import CURRENT_TERMS_VERSION
from app.models import User

logger = logging.getLogger(__name__)


def accept_terms(db: Session, user: User, version: str) -> None:
    """Record consent to the current documents and the adult confirmation."""
    if version != CURRENT_TERMS_VERSION:
        message = "This is not the current version. Update the app and try again."
        raise ValidationFailedError(message, errors=[{"field": "version", "message": message}])
    now = datetime.now(UTC)
    user.terms_version = version
    user.terms_accepted_at = now
    if user.adult_confirmed_at is None:
        user.adult_confirmed_at = now
    db.commit()
    # Consent record (docs/SECURITY.md §8): the account and the version only.
    logger.info("Terms accepted", extra={"user_id": str(user.id), "terms_version": version})
