"""POST /api/v1/auth/login (T-103, docs/API_DOCUMENTATION.md §3.2, docs/SECURITY.md §2)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from argon2 import PasswordHasher, Type
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RefreshToken, User
from tests.auth_support import LOGIN_URL, sign_in
from tests.factories import TEST_PASSWORD

pytestmark = pytest.mark.integration


def test_login_returns_the_user_and_a_new_session(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory(email="ravi@example.test")

    response = client.post(
        LOGIN_URL,
        json={"email": "RAVI@Example.test", "password": TEST_PASSWORD, "device_name": "Laptop"},
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["user"]["id"] == str(user.id)
    assert body["tokens"]["refresh_token"].startswith("rt_")
    assert user.last_login_at is not None
    stored = db_session.scalars(select(RefreshToken).where(RefreshToken.user_id == user.id)).one()
    assert stored.device_name == "Laptop"


def failed_login(client: TestClient, email: str, password: str) -> dict[str, object]:
    response = client.post(LOGIN_URL, json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    body: dict[str, object] = response.json()
    body.pop("request_id")
    return body


def test_wrong_password_and_unknown_email_get_the_same_answer(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()

    wrong_password = failed_login(client, user.email, "not the password at all")
    unknown_email = failed_login(client, "nobody@example.test", TEST_PASSWORD)

    assert wrong_password == unknown_email
    assert wrong_password["code"] == "invalid_credentials"
    assert wrong_password["title"] == "Invalid email or password"


@pytest.mark.parametrize(
    "state",
    # Deletion requested more than 30 days ago: past the grace period, the account is
    # waiting to be purged and signing in no longer restores it (T-402).
    [{"is_active": False}, {"deletion_requested_at": datetime.now(UTC) - timedelta(days=31)}],
)
def test_disabled_accounts_cannot_log_in(
    client: TestClient, user_factory: Callable[..., User], state: dict[str, object]
) -> None:
    user = user_factory(**state)

    assert failed_login(client, user.email, TEST_PASSWORD)["code"] == "invalid_credentials"


def test_outdated_password_hashes_are_upgraded_at_login(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    weaker = PasswordHasher(time_cost=1, memory_cost=8 * 1024, parallelism=1, type=Type.ID)
    user = user_factory(password_hash=weaker.hash(TEST_PASSWORD))

    sign_in(client, user)

    assert user.password_hash.startswith("$argon2id$v=19$m=65536,t=3,p=1$")


def test_each_login_starts_a_separate_session(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()

    sign_in(client, user, device_name="Phone")
    sign_in(client, user, device_name="Laptop")

    families = db_session.scalars(
        select(RefreshToken.family_id).where(RefreshToken.user_id == user.id)
    ).all()
    assert len(set(families)) == 2


def test_missing_fields_are_rejected(client: TestClient) -> None:
    response = client.post(LOGIN_URL, json={"email": "ravi@example.test"})

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "password"
