"""Data access for refresh tokens (docs/DATABASE.md §4.3).

`get_by_hash_for_update` is the one lookup without a user ID: the refresh endpoint is called
without an access token, and the hash itself identifies the row. Everything else is scoped
to a user.
"""

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import RefreshToken


def get_by_hash_for_update(db: Session, token_hash: str) -> RefreshToken | None:
    """Fetch and lock the token's row until the transaction ends.

    The lock makes two concurrent refreshes with the same token run one after the other,
    so the second one sees the token as used and triggers reuse detection.
    """
    return db.scalars(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    ).one_or_none()


def session_started_at(db: Session, user_id: uuid.UUID, family_id: uuid.UUID) -> datetime:
    """When the login session began: the creation time of its first refresh token."""
    started: datetime | None = db.scalar(
        select(func.min(RefreshToken.created_at)).where(
            RefreshToken.user_id == user_id, RefreshToken.family_id == family_id
        )
    )
    if started is None:  # pragma: no cover - a session always has at least one token
        raise LookupError("unknown session")
    return started


def revoke_session(db: Session, user_id: uuid.UUID, family_id: uuid.UUID, now: datetime) -> None:
    """Revoke every token of one login session (logout, or reuse detected)."""
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


def revoke_other_sessions(
    db: Session, user_id: uuid.UUID, keep_family_id: uuid.UUID, now: datetime
) -> None:
    """Revoke every session of the user except one (after a password change)."""
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.family_id != keep_family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


def revoke_all_sessions(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    """Revoke every token of every session of the user (logout everywhere)."""
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
