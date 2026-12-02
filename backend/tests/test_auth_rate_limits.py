"""Rate limits on /api/v1/auth/login and /register (T-105, docs/SECURITY.md §8)."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from app.core.errors import PROBLEM_CONTENT_TYPE
from app.main import app
from app.models import User
from tests.auth_support import LOGIN_URL, REGISTER_URL, register_payload
from tests.factories import TEST_PASSWORD

pytestmark = pytest.mark.integration

WRONG_PASSWORD = "not the right password"


def login(client: TestClient, email: str, password: str) -> Response:
    return client.post(LOGIN_URL, json={"email": email, "password": password})


def other_ip_client() -> TestClient:
    """A client that connects from a different address (same app and test database)."""
    return TestClient(app, client=("203.0.113.9", 50000))


def assert_rate_limited(response: Response, max_wait: int) -> None:
    assert response.status_code == 429
    assert response.headers["content-type"] == PROBLEM_CONTENT_TYPE
    assert response.json()["code"] == "rate_limited"
    assert 1 <= int(response.headers["retry-after"]) <= max_wait


def test_five_failed_logins_pause_sign_in_even_with_the_right_password(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    for _ in range(5):
        assert login(client, user.email, WRONG_PASSWORD).status_code == 401

    assert_rate_limited(login(client, user.email, TEST_PASSWORD), max_wait=60)


def test_failed_logins_for_unknown_emails_are_limited_too(client: TestClient) -> None:
    for _ in range(5):
        assert login(client, "nobody@example.test", WRONG_PASSWORD).status_code == 401

    assert_rate_limited(login(client, "nobody@example.test", WRONG_PASSWORD), max_wait=60)


def test_the_pause_applies_per_ip_and_email(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    locked = user_factory()
    other = user_factory()
    for _ in range(5):
        login(client, locked.email, WRONG_PASSWORD)

    # Another account from the same IP, and the same account from another IP, still work.
    assert login(client, other.email, TEST_PASSWORD).status_code == 200
    with other_ip_client() as elsewhere:
        assert login(elsewhere, locked.email, TEST_PASSWORD).status_code == 200


def test_the_email_case_does_not_dodge_the_limit(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory(email="meera@example.test")
    for variant in ["meera@example.test", "MEERA@example.test", "Meera@Example.Test"] * 2:
        login(client, variant, WRONG_PASSWORD)

    assert_rate_limited(login(client, user.email, TEST_PASSWORD), max_wait=60)


def test_a_successful_login_resets_the_count(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    for _ in range(4):
        login(client, user.email, WRONG_PASSWORD)
    assert login(client, user.email, TEST_PASSWORD).status_code == 200

    for _ in range(4):
        assert login(client, user.email, WRONG_PASSWORD).status_code == 401
    assert login(client, user.email, TEST_PASSWORD).status_code == 200


def test_successful_logins_are_never_limited(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()

    for _ in range(10):
        assert login(client, user.email, TEST_PASSWORD).status_code == 200


def test_registration_allows_three_attempts_per_minute_per_ip(client: TestClient) -> None:
    for _ in range(3):
        assert client.post(REGISTER_URL, json=register_payload()).status_code == 201

    assert_rate_limited(client.post(REGISTER_URL, json=register_payload()), max_wait=60)
    with other_ip_client() as elsewhere:
        assert elsewhere.post(REGISTER_URL, json=register_payload()).status_code == 201


def test_registration_attempts_that_fail_still_count(client: TestClient) -> None:
    """Rejected attempts (taken email, weak password) count, so probing is slowed too."""
    client.post(REGISTER_URL, json=register_payload(email="probe@example.test"))
    client.post(REGISTER_URL, json=register_payload(email="probe@example.test"))  # 409
    client.post(REGISTER_URL, json=register_payload(password="qwertyuiop"))  # 422

    assert_rate_limited(client.post(REGISTER_URL, json=register_payload()), max_wait=60)


def test_malformed_requests_do_not_use_up_the_allowance(client: TestClient) -> None:
    for _ in range(5):
        assert client.post(REGISTER_URL, json={"email": "x"}).status_code == 422

    assert client.post(REGISTER_URL, json=register_payload()).status_code == 201
