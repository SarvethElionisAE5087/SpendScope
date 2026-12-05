"""User accounts (docs/DATABASE.md §4.1)."""

import uuid
from datetime import datetime

from sqlalchemy import Index, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    # Stored lower-cased by the registration service; the unique index on lower(email) keeps
    # uniqueness case-insensitive even if a mixed-case value ever slips through.
    email: Mapped[str] = mapped_column(String(320))
    # Argon2id hash in PHC format (T-102). Never returned by the API or logged.
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    email_verified_at: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    last_login_at: Mapped[datetime | None]
    # Set when onboarding finishes; drives the app's onboarding redirect.
    onboarding_completed_at: Mapped[datetime | None]
    # Start of the account deletion grace period.
    deletion_requested_at: Mapped[datetime | None]
    # When the user confirmed being 18 or older (DPDP Act 2023 §9; T-407).
    adult_confirmed_at: Mapped[datetime | None]
    # Consent record (DPDP Act 2023): which version of the terms and privacy notice the user
    # accepted, and when. Set at registration; updated when the user accepts new terms.
    terms_version: Mapped[str] = mapped_column(String(20))
    terms_accepted_at: Mapped[datetime]


Index("users_email_lower_uq", func.lower(User.email), unique=True)
