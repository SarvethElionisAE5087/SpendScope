"""The terms of use and privacy notice in force (T-407, T-409; docs/legal/), and the AI
assistant's separate consent (docs/SECURITY.md §10).

Bump CURRENT_TERMS_VERSION when either document changes in a way users must accept again;
the app then asks every signed-in user to accept the new version.

Bump CURRENT_AI_CONSENT_VERSION when what the AI consent screen says changes, for example a
new AI provider (D-10): the assistant is then off for everyone until they agree again.
"""

from app.models import User, UserFinancialProfile

CURRENT_TERMS_VERSION = "2026-12"
# 2026-12-13: names the provider, Google's Gemini API on its free tier (D-10).
CURRENT_AI_CONSENT_VERSION = "2026-12-13"


def has_current_consent(user: User) -> bool:
    """True when the user accepted the current documents and confirmed being 18 or older."""
    return user.terms_version == CURRENT_TERMS_VERSION and user.adult_confirmed_at is not None


def has_current_ai_consent(profile: UserFinancialProfile) -> bool:
    """True when the assistant is on and the user agreed to the current AI consent text."""
    return profile.ai_assistant_enabled and profile.ai_consent_version == CURRENT_AI_CONSENT_VERSION
