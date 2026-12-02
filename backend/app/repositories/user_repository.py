"""Data access for users and the rows created with them (docs/DATABASE.md §4.1, §4.2, §4.13)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import NotificationPreferences, User, UserFinancialProfile


def get_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    """Case-insensitive lookup, matching the unique index on lower(email)."""
    return db.scalars(select(User).where(func.lower(User.email) == email.lower())).one_or_none()


def get_profile(db: Session, user_id: uuid.UUID) -> UserFinancialProfile | None:
    return db.get(UserFinancialProfile, user_id)


def add_default_profile(db: Session, user_id: uuid.UUID) -> UserFinancialProfile:
    """Insert a profile with the database defaults unless one exists, and return it.

    ON CONFLICT DO NOTHING makes two simultaneous requests safe: the second insert waits
    for the first to commit and then does nothing, instead of failing.
    """
    db.execute(insert(UserFinancialProfile).values(user_id=user_id).on_conflict_do_nothing())
    profile = db.get(UserFinancialProfile, user_id)
    if profile is None:  # cannot happen: the row was inserted or already existed
        raise RuntimeError("profile was not created")
    return profile


def add_with_defaults(db: Session, user: User) -> None:
    """Add a new user with an empty profile and default notification preferences.

    The profile's currency, time zone and locale take the India defaults from the database
    (decision D-15). The user row is written first (flush) because the models have no ORM
    relationships, so SQLAlchemy would not know to insert it before the rows that reference
    it. Raises IntegrityError if the email is already taken.
    """
    db.add(user)
    db.flush()
    db.add_all([UserFinancialProfile(user_id=user.id), NotificationPreferences(user_id=user.id)])
