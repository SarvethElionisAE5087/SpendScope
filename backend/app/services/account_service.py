"""Account deletion (T-402, docs/SECURITY.md §8, PRD FR-11).

Deleting asks for the password, then signs the account out everywhere at once: refresh
tokens are revoked and access tokens stop working because the account can no longer sign in
(`auth_service.can_sign_in`). Signing in with the password during the grace period cancels
the deletion. After the grace period `purge_deleted_accounts` removes the account and,
through `ON DELETE CASCADE`, everything it owns, then its receipt images.
"""

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import ValidationFailedError
from app.core.security import verify_password
from app.integrations.storage import FileStore
from app.models import User
from app.repositories import export_repository, refresh_token_repository
from app.services import receipt_service
from app.services.auth_service import DELETION_GRACE, WRONG_PASSWORD_CODE

logger = logging.getLogger(__name__)


def purge_after(user: User) -> datetime | None:
    if user.deletion_requested_at is None:
        return None
    return user.deletion_requested_at + DELETION_GRACE


def request_deletion(db: Session, user: User, password: str) -> datetime:
    """Schedule the account for deletion; returns when it will be purged."""
    if not verify_password(user.password_hash, password):
        message = "The password is incorrect."
        raise ValidationFailedError(
            message, code=WRONG_PASSWORD_CODE, errors=[{"field": "password", "message": message}]
        )
    now = datetime.now(UTC)
    user.deletion_requested_at = now
    refresh_token_repository.revoke_all_sessions(db, user.id, now)
    db.commit()
    # Security event (docs/SECURITY.md §8): the account ID only.
    logger.info("Account deletion requested", extra={"user_id": str(user.id)})
    return now + DELETION_GRACE


def purge_deleted_accounts(
    db: Session, now: datetime | None = None, store: FileStore | None = None
) -> int:
    """Remove accounts whose grace period has ended. Run daily (docs/SECURITY.md §8)."""
    cutoff = (now or datetime.now(UTC)) - DELETION_GRACE
    user_ids = export_repository.users_due_for_purge(db, cutoff)
    for user_id in user_ids:
        export_repository.delete_user(db, user_id)
    db.commit()
    # Files go only after the rows are gone for good.
    for user_id in user_ids:
        receipt_service.delete_user_files(user_id, store)
        logger.info("Account purged", extra={"user_id": str(user_id)})
    return len(user_ids)
