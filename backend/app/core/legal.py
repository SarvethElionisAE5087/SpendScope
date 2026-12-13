"""The terms of use and privacy notice in force (T-407, T-409; docs/legal/), and the AI
assistant's separate consent (docs/SECURITY.md §10).

Bump CURRENT_TERMS_VERSION when either document changes in a way users must accept again;
the app then asks every signed-in user to accept the new version.

Bump CURRENT_AI_CONSENT_VERSION when what the AI consent screen says changes, for example a
new AI provider (D-10): the assistant is then off for everyone until they agree again.

The Privacy Notice describes the AI provider as real users get it: Google's Gemini API on
its paid plan. The AI consent text describes the free tier used in development, so a
production server refuses to start with it (`check_ai_consent_for_production`).
"""

from app.core.config import Settings
from app.models import User, UserFinancialProfile

# 2026-12-13: the Privacy Notice names Google's Gemini API and processing outside India.
CURRENT_TERMS_VERSION = "2026-12-13"
# 2026-12-13: names the provider, Google's Gemini API on its free tier (D-10).
CURRENT_AI_CONSENT_VERSION = "2026-12-13"
# AI consent texts that describe Google's free tier: for development and tests only (D-10).
# Before real users, the text must describe the paid plan as Privacy Notice §3 does, under a
# new version on both sides.
FREE_TIER_AI_CONSENT_VERSIONS = frozenset({"2026-12-13"})


class LegalTextsNotReadyError(RuntimeError):
    """The server's settings and its consent texts do not fit together."""


def check_ai_consent_for_production(settings: Settings) -> None:
    """Refuse a production server with a real AI provider whose consent text describes the
    free tier: users would be told something untrue, and it would not match the Privacy
    Notice (DEPLOYMENT.md §7)."""
    if (
        settings.environment == "production"
        and settings.ai_provider == "gemini"
        and CURRENT_AI_CONSENT_VERSION in FREE_TIER_AI_CONSENT_VERSIONS
    ):
        raise LegalTextsNotReadyError(
            f"AI consent text {CURRENT_AI_CONSENT_VERSION} describes the Gemini free tier; "
            "write the paid-plan text with a new version before production (D-10)"
        )


def has_current_consent(user: User) -> bool:
    """True when the user accepted the current documents and confirmed being 18 or older."""
    return user.terms_version == CURRENT_TERMS_VERSION and user.adult_confirmed_at is not None


def has_current_ai_consent(profile: UserFinancialProfile) -> bool:
    """True when the assistant is on and the user agreed to the current AI consent text."""
    return profile.ai_assistant_enabled and profile.ai_consent_version == CURRENT_AI_CONSENT_VERSION
