"""Refresh tokens for login sessions (docs/DATABASE.md §4.3, docs/SECURITY.md §3.3).

Only a SHA-256 hash of each opaque token is stored, so a database leak does not reveal
usable tokens. All rotations of one login share a `family_id`: presenting a token that was
already used revokes the whole family, because it suggests the token was stolen.
"""

import uuid
from datetime import datetime

from sqlalchemy import CHAR, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id


class RefreshToken(TimestampMixin, Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("refresh_tokens_user_id_family_id_idx", "user_id", "family_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    family_id: Mapped[uuid.UUID]
    # SHA-256 of the token, as 64 hex characters. The token itself is never stored.
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    # For example "Android - Pixel 7", shown when the user reviews their sessions.
    device_name: Mapped[str | None] = mapped_column(String(100))
    expires_at: Mapped[datetime]
    # Set when this token is rotated; reuse after that means the family is revoked.
    used_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
