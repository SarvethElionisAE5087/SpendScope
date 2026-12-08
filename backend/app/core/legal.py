"""The terms of use and privacy notice in force (T-407, T-409; docs/legal/).

Bump CURRENT_TERMS_VERSION when either document changes in a way users must accept again;
the app then asks every signed-in user to accept the new version.
"""

from app.models import User

CURRENT_TERMS_VERSION = "2026-12"


def has_current_consent(user: User) -> bool:
    """True when the user accepted the current documents and confirmed being 18 or older."""
    return user.terms_version == CURRENT_TERMS_VERSION and user.adult_confirmed_at is not None
