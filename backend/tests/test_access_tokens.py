"""Which access tokens the API accepts (docs/SECURITY.md §3.1 and §3.2).

POST /auth/logout is used as the protected endpoint: 204 means the token was accepted.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from tests.auth_support import LOGOUT_URL, OMIT, bearer, forge_access_token, sign_in

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC)


def status_with(client: TestClient, headers: dict[str, str]) -> tuple[int, str | None]:
    response = client.post(LOGOUT_URL, headers=headers)
    code = None if response.status_code == 204 else response.json()["code"]
    return response.status_code, code


def test_a_token_from_login_is_accepted(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    tokens = sign_in(client, user_factory())

    assert status_with(client, bearer(tokens["access_token"])) == (204, None)


def test_a_token_just_past_expiry_is_accepted_within_the_clock_allowance(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    token = forge_access_token(user_factory().id, exp=datetime.now(UTC) - timedelta(seconds=10))

    assert status_with(client, bearer(token)) == (204, None)


def test_expired_tokens_get_a_specific_code(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    token = forge_access_token(
        user_factory().id,
        iat=NOW - timedelta(hours=1),
        exp=NOW - timedelta(minutes=45),
    )

    assert status_with(client, bearer(token)) == (401, "token_expired")


@pytest.mark.parametrize(
    "overrides",
    [
        {"secret": "a-different-signing-key-that-is-long-enough"},
        {"algorithm": "none"},
        {"algorithm": "HS512", "secret": "k" * 64},  # a valid HS512 token, wrong algorithm
        {"aud": "someone-else"},
        {"iss": "someone-else"},
        {"type": "refresh"},
        {"sid": OMIT},
        {"jti": OMIT},
        {"exp": OMIT},
        {"sid": "not-a-uuid"},
    ],
    ids=lambda overrides: ",".join(
        f"{k}={v if v is not OMIT else 'missing'}" for k, v in overrides.items()
    ),
)
def test_forged_or_malformed_tokens_are_rejected(
    client: TestClient, user_factory: Callable[..., User], overrides: dict[str, Any]
) -> None:
    token = forge_access_token(user_factory().id, **overrides)

    assert status_with(client, bearer(token)) == (401, "not_authenticated")


@pytest.mark.parametrize(
    "header",
    ["Bearer", "Bearer not-a-jwt", "Basic dXNlcjpwYXNz", "bearer"],
)
def test_malformed_authorization_headers_are_rejected(client: TestClient, header: str) -> None:
    assert status_with(client, {"Authorization": header}) == (401, "not_authenticated")


def test_tokens_of_disabled_or_deleted_users_are_rejected(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    disabled = user_factory()
    deleted = user_factory()
    disabled_token = forge_access_token(disabled.id)
    deleted_token = forge_access_token(deleted.id)
    disabled.is_active = False
    db_session.delete(deleted)
    db_session.flush()

    assert status_with(client, bearer(disabled_token)) == (401, "not_authenticated")
    assert status_with(client, bearer(deleted_token)) == (401, "not_authenticated")
