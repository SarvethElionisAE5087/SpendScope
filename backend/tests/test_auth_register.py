"""POST /api/v1/auth/register (T-103, docs/API_DOCUMENTATION.md §3.1)."""

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.legal import CURRENT_TERMS_VERSION
from app.core.security import decode_access_token, hash_refresh_token
from app.models import NotificationPreferences, RefreshToken, User, UserFinancialProfile
from app.repositories import user_repository
from tests.auth_support import REGISTER_URL, STRONG_PASSWORD, register_payload

pytestmark = pytest.mark.integration


def test_register_creates_the_account_and_signs_in(client: TestClient, db_session: Session) -> None:
    response = client.post(REGISTER_URL, json=register_payload(email="  Asha@Example.TEST "))

    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    user = body["user"]
    assert set(user) == {
        "id",
        "email",
        "display_name",
        "email_verified",
        "onboarding_completed",
        "accepted_current_terms",
        "created_at",
    }
    assert user["email"] == "asha@example.test"  # trimmed and lower-cased
    assert user["display_name"] == "Asha"
    assert user["email_verified"] is False
    assert user["onboarding_completed"] is False

    tokens = body["tokens"]
    assert tokens["token_type"] == "Bearer"
    assert tokens["expires_in"] == 15 * 60
    assert tokens["refresh_expires_in"] == 30 * 24 * 60 * 60
    assert tokens["refresh_token"].startswith("rt_")
    claims = decode_access_token(
        tokens["access_token"], secret=get_settings().jwt_secret.get_secret_value()
    )
    user_id = uuid.UUID(user["id"])
    assert claims.user_id == user_id

    stored_user = db_session.get(User, user_id)
    assert stored_user is not None
    assert stored_user.password_hash.startswith("$argon2id$")
    # Consent record: the accepted version and the server's time of acceptance.
    assert stored_user.terms_version == CURRENT_TERMS_VERSION
    assert abs(stored_user.terms_accepted_at - datetime.now(UTC)) < timedelta(minutes=1)
    profile = db_session.get(UserFinancialProfile, user_id)
    assert profile is not None
    assert profile.base_currency == "INR"
    assert db_session.get(NotificationPreferences, user_id) is not None

    stored_token = db_session.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user_id)
    ).one()
    assert stored_token.token_hash == hash_refresh_token(tokens["refresh_token"])
    assert stored_token.family_id == claims.session_id
    assert stored_token.device_name == "Android - Pixel 7"


def test_responses_and_logs_never_contain_the_password_or_tokens(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        response = client.post(REGISTER_URL, json=register_payload())

    tokens = response.json()["tokens"]
    assert STRONG_PASSWORD not in response.text
    assert "argon2" not in response.text
    for secret in (STRONG_PASSWORD, tokens["refresh_token"], tokens["access_token"]):
        assert secret not in caplog.text


def test_email_already_registered_in_any_case(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user_factory(email="ravi@example.test")

    response = client.post(REGISTER_URL, json=register_payload(email="RAVI@example.test"))

    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


def test_simultaneous_registrations_are_caught_by_the_database(
    client: TestClient,
    user_factory: Callable[..., User],
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If two requests pass the email check at the same moment, the unique index wins."""
    user_factory(email="meera@example.test")
    db_session.commit()
    monkeypatch.setattr(user_repository, "get_by_email", lambda _db, _email: None)

    response = client.post(REGISTER_URL, json=register_payload(email="meera@example.test"))

    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("short1234", "at least 10"),
        ("qwertyuiop", "too common"),
        ("x" * 129, "at most 128"),
    ],
)
def test_password_policy_is_enforced(client: TestClient, password: str, message: str) -> None:
    response = client.post(REGISTER_URL, json=register_payload(password=password))

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"][0]["field"] == "password"
    assert message in body["errors"][0]["message"]
    assert password not in response.text


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"email": "not-an-email"}, "email"),
        ({"email": "a@b"}, "email"),
        ({"display_name": "   "}, "display_name"),
        ({"display_name": "Asha\u0007"}, "display_name"),
        ({"display_name": "x" * 101}, "display_name"),
        ({"accepted_terms_version": ""}, "accepted_terms_version"),
        ({"is_admin": True}, "is_admin"),  # unknown fields are rejected
    ],
)
def test_invalid_input_is_rejected(
    client: TestClient, overrides: dict[str, Any], field: str
) -> None:
    response = client.post(REGISTER_URL, json=register_payload(**overrides))

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


def test_required_fields(client: TestClient) -> None:
    response = client.post(REGISTER_URL, json={})

    assert response.status_code == 422
    fields = {error["field"] for error in response.json()["errors"]}
    assert fields == {
        "email",
        "password",
        "display_name",
        "accepted_terms_version",
        "confirmed_adult",
    }
