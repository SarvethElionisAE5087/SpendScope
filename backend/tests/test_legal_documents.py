"""The terms of use and privacy notice in force, and the AI consent text's limit to
development (T-409, M5B step 6, D-10; docs/legal/, docs/DEPLOYMENT.md §7).

The app shows its own copies of docs/legal and checks that they match
(frontend/spendscope_app/test/features/legal/legal_test.dart).
"""

import re
from pathlib import Path

import pytest

from app import main
from app.core import legal
from app.core.legal import (
    CURRENT_TERMS_VERSION,
    FREE_TIER_AI_CONSENT_VERSIONS,
    LegalTextsNotReadyError,
    check_ai_consent_for_production,
)
from tests.test_config import STRONG_SECRET, make_settings

LEGAL = Path(__file__).resolve().parents[2] / "docs" / "legal"
GEMINI_PAID = {
    "ai_provider": "gemini",
    "ai_api_key": "test-key-not-real",
    "ai_model": "gemini-3.5-flash-lite",
    "ai_input_usd_per_mtok": "0.30",
    "ai_output_usd_per_mtok": "2.50",
}


def read(name: str) -> str:
    return (LEGAL / name).read_text(encoding="utf-8")


def section(text: str, number: int) -> str:
    """The text of `## <number>. ...` up to the next heading of that level."""
    match = re.search(rf"^## {number}\. .*?(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, f"no section {number}"
    return match.group()


# --- The documents ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["PRIVACY_NOTICE.md", "TERMS_OF_USE.md"])
def test_both_documents_state_the_version_users_accept(name: str) -> None:
    assert f"Version {CURRENT_TERMS_VERSION} ·" in read(name)


def test_the_privacy_notice_names_its_version_at_the_end() -> None:
    assert f"this is version {CURRENT_TERMS_VERSION}." in section(read("PRIVACY_NOTICE.md"), 12)


def test_the_privacy_notice_names_the_ai_provider_and_where_it_processes() -> None:
    notice = read("PRIVACY_NOTICE.md")

    assert "Gemini API" in section(notice, 3)
    assert "Google" in section(notice, 4)
    assert "outside India" in section(notice, 5)
    assert "55 days" in section(notice, 6)
    # As real users get it: the paid plan, which does not use the data to improve products.
    assert "does not use it to improve its products" in section(notice, 3)


def test_the_privacy_notice_lists_what_is_never_sent_to_the_provider() -> None:
    never_sent = next(
        line for line in section(read("PRIVACY_NOTICE.md"), 3).splitlines() if "Never sent" in line
    )

    for item in ("notes", "merchants", "email", "date of birth", "password", "images"):
        assert item in never_sent


def test_the_terms_point_to_the_ai_provider() -> None:
    assert "Gemini API" in read("TERMS_OF_USE.md")


# --- The AI consent text before real users ---------------------------------------------------


def test_the_current_ai_consent_text_describes_the_free_tier() -> None:
    """When this fails, the paid-plan text has arrived: update DEPLOYMENT.md §7."""
    assert legal.CURRENT_AI_CONSENT_VERSION in FREE_TIER_AI_CONSENT_VERSIONS


def test_production_refuses_the_free_tier_consent_text() -> None:
    settings = make_settings(**GEMINI_PAID, environment="production", jwt_secret=STRONG_SECRET)

    with pytest.raises(LegalTextsNotReadyError, match="paid-plan text"):
        check_ai_consent_for_production(settings)


def test_the_server_does_not_start_with_it(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(**GEMINI_PAID, environment="production", jwt_secret=STRONG_SECRET)
    monkeypatch.setattr(main, "get_settings", lambda: settings)

    with pytest.raises(LegalTextsNotReadyError):
        main.create_app()


def test_production_accepts_a_paid_plan_consent_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(legal, "CURRENT_AI_CONSENT_VERSION", "2027-01-01")
    settings = make_settings(**GEMINI_PAID, environment="production", jwt_secret=STRONG_SECRET)

    check_ai_consent_for_production(settings)


@pytest.mark.parametrize(
    "overrides",
    [
        {"environment": "development", **GEMINI_PAID},
        {"environment": "development", "ai_provider": "gemini", "ai_api_key": "test-key"},
        {"environment": "production", "jwt_secret": STRONG_SECRET},  # assistant off
    ],
)
def test_the_free_tier_consent_text_is_fine_outside_production_or_with_no_provider(
    overrides: dict[str, str],
) -> None:
    check_ai_consent_for_production(make_settings(**overrides))
