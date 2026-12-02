"""POST /api/v1/auth/change-password (T-110, docs/API_DOCUMENTATION.md §3.3b)."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models import User
from tests.auth_support import LOGIN_URL, REFRESH_URL, STRONG_PASSWORD, bearer, sign_in
from tests.factories import TEST_PASSWORD

pytestmark = pytest.mark.integration

CHANGE_PASSWORD_URL = "/api/v1/auth/change-password"
ME_URL = "/api/v1/users/me"


def change(client: TestClient, tokens: dict[str, Any], *, current: str, new: str) -> Any:
    return client.post(
        CHANGE_PASSWORD_URL,
        headers=bearer(tokens["access_token"]),
        json={"current_password": current, "new_password": new},
    )


def login(client: TestClient, user: User, password: str) -> int:
    response = client.post(LOGIN_URL, json={"email": user.email, "password": password})
    return response.status_code


def test_the_new_password_replaces_the_old_one(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    tokens = sign_in(client, user)

    response = change(client, tokens, current=TEST_PASSWORD, new=STRONG_PASSWORD)

    assert response.status_code == 204
    assert response.headers["cache-control"] == "no-store"
    assert login(client, user, STRONG_PASSWORD) == 200
    assert login(client, user, TEST_PASSWORD) == 401


def test_other_sessions_are_signed_out_and_this_one_stays(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    phone = sign_in(client, user, device_name="Phone")
    laptop = sign_in(client, user, device_name="Laptop")

    assert change(client, phone, current=TEST_PASSWORD, new=STRONG_PASSWORD).status_code == 204

    laptop_refresh = client.post(REFRESH_URL, json={"refresh_token": laptop["refresh_token"]})
    phone_refresh = client.post(REFRESH_URL, json={"refresh_token": phone["refresh_token"]})
    assert laptop_refresh.status_code == 401
    assert phone_refresh.status_code == 200
    assert client.get(ME_URL, headers=bearer(phone["access_token"])).status_code == 200


def test_a_wrong_current_password_changes_nothing(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    tokens = sign_in(client, user)

    response = change(client, tokens, current="not the password", new=STRONG_PASSWORD)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "wrong_password"
    assert body["errors"] == [
        {"field": "current_password", "message": "The current password is incorrect."}
    ]
    assert login(client, user, TEST_PASSWORD) == 200


@pytest.mark.parametrize(
    ("new_password", "message"),
    [
        ("short", "Use at least 10 characters."),
        ("password123", "too common"),
        (TEST_PASSWORD, "different from your current one"),
    ],
)
def test_the_new_password_must_meet_the_rules(
    client: TestClient,
    user_factory: Callable[..., User],
    new_password: str,
    message: str,
) -> None:
    user = user_factory()
    tokens = sign_in(client, user)

    response = change(client, tokens, current=TEST_PASSWORD, new=new_password)

    assert response.status_code == 422
    [error] = response.json()["errors"]
    assert error["field"] == "new_password"
    assert message in error["message"]
    assert login(client, user, TEST_PASSWORD) == 200


def test_a_signed_in_user_is_required(client: TestClient) -> None:
    response = client.post(
        CHANGE_PASSWORD_URL,
        json={"current_password": TEST_PASSWORD, "new_password": STRONG_PASSWORD},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "body",
    [
        {"current_password": TEST_PASSWORD},
        {"new_password": STRONG_PASSWORD},
        {"current_password": TEST_PASSWORD, "new_password": STRONG_PASSWORD, "email": "x@y.z"},
    ],
)
def test_malformed_requests_are_rejected(
    client: TestClient, user_factory: Callable[..., User], body: dict[str, str]
) -> None:
    tokens = sign_in(client, user_factory())

    response = client.post(CHANGE_PASSWORD_URL, headers=bearer(tokens["access_token"]), json=body)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_repeated_wrong_passwords_pause_password_changes(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    tokens = sign_in(client, user)
    for _ in range(5):
        assert change(client, tokens, current="guess", new=STRONG_PASSWORD).status_code == 422

    # Paused even with the right password, so guessing cannot continue.
    response = change(client, tokens, current=TEST_PASSWORD, new=STRONG_PASSWORD)

    assert response.status_code == 429
    assert response.json()["code"] == "rate_limited"
    assert int(response.headers["retry-after"]) > 0
    assert login(client, user, TEST_PASSWORD) == 200


def test_the_pause_applies_to_one_account_only(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    locked = sign_in(client, user_factory())
    for _ in range(5):
        change(client, locked, current="guess", new=STRONG_PASSWORD)

    other = sign_in(client, user_factory())

    assert change(client, other, current=TEST_PASSWORD, new=STRONG_PASSWORD).status_code == 204


def test_logs_record_the_change_but_never_the_passwords(
    client: TestClient,
    user_factory: Callable[..., User],
    caplog: pytest.LogCaptureFixture,
) -> None:
    user = user_factory()
    tokens = sign_in(client, user)

    with caplog.at_level("INFO"):
        change(client, tokens, current=TEST_PASSWORD, new=STRONG_PASSWORD)

    assert any("Password changed" in record.getMessage() for record in caplog.records)
    assert TEST_PASSWORD not in caplog.text
    assert STRONG_PASSWORD not in caplog.text
