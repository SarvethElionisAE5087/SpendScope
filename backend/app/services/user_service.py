"""The signed-in user's account and financial profile (T-106, docs/DATABASE.md §4.1, §4.2).

Everything here acts on the authenticated user only: no function takes another user's ID.
"""

import logging
from collections.abc import Mapping
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import User, UserFinancialProfile
from app.repositories import user_repository

logger = logging.getLogger(__name__)

# Profile fields the user may change. The AI assistant switch is deliberately absent: it is
# changed only through its consent flow (docs/SECURITY.md §10).
EDITABLE_PROFILE_FIELDS = frozenset(
    {
        "base_currency",
        "time_zone",
        "locale",
        "first_name",
        "last_name",
        "date_of_birth",
        "country_code",
        "occupation",
        "employment_type",
        "household_size",
        "dependents",
        "financial_goals_note",
    }
)


def get_profile(db: Session, user: User) -> UserFinancialProfile:
    """The user's profile. Created with the defaults if it is missing.

    Registration always creates a profile; the repair covers accounts created any other
    way, so a missing row does not turn into a server error.
    """
    profile = user_repository.get_profile(db, user.id)
    if profile is None:
        logger.warning("Profile missing; created with defaults", extra={"user_id": str(user.id)})
        profile = user_repository.add_default_profile(db, user.id)
        db.commit()
    return profile


def update_display_name(db: Session, user: User, display_name: str) -> None:
    user.display_name = display_name
    db.commit()


def update_profile(db: Session, user: User, changes: Mapping[str, object]) -> UserFinancialProfile:
    """Apply the given fields only; a value of None clears an optional field."""
    unknown = set(changes) - EDITABLE_PROFILE_FIELDS
    if unknown:  # the request schema already prevents this; never update other columns
        raise ValueError(f"not editable: {sorted(unknown)}")
    profile = get_profile(db, user)
    for field, value in changes.items():
        setattr(profile, field, value)
    db.commit()
    return profile


def complete_onboarding(db: Session, user: User) -> None:
    """Mark onboarding as finished. Calling it again keeps the original time."""
    if user.onboarding_completed_at is None:
        user.onboarding_completed_at = datetime.now(UTC)
        db.commit()
