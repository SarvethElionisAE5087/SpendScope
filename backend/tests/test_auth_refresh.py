"""POST /api/v1/auth/refresh: rotation and reuse detection (T-103, docs/SECURITY.md §3.3)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_refresh_token
from app.models import RefreshToken, User
from tests.auth_support import REFRESH_URL, sign_in

pytestmark = pytest.mark.integration


def refresh(client: TestClient, refresh_token: str) -> Response:
    return client.post(REFRESH_URL, json={"refresh_token": refresh_token})


def stored_token(db_session: Session, refresh_token: str) -> RefreshToken:
    return db_session.scalars(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(refresh_token))
    ).one()


@pytest.fixture
def signed_in(client: TestClient, user_factory: Callable[..., User]) -> tuple[User, dict[str, Any]]:
    user = user_factory()
    return user, sign_in(client, user)


def test_refresh_rotates_the_token_within_the_same_session(
    client: TestClient, db_session: Session, signed_in: tuple[User, dict[str, Any]]
) -> None:
    _, tokens = signed_in

    response = refresh(client, tokens["refresh_token"])

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    new_tokens = response.json()
    assert set(new_tokens) == {
        "token_type",
        "access_token",
        "expires_in",
        "refresh_token",
        "refresh_expires_in",
    }
    assert new_tokens["refresh_token"] != tokens["refresh_token"]
    old, new = (
        stored_token(db_session, tokens["refresh_token"]),
        stored_token(db_session, new_tokens["refresh_token"]),
    )
    assert old.used_at is not None
    assert new.used_at is None
    assert new.family_id == old.family_id
    assert new.device_name == old.device_name


def test_reusing_a_rotated_token_signs_out_the_whole_session(
    client: TestClient, db_session: Session, signed_in: tuple[User, dict[str, Any]]
) -> None:
    _, tokens = signed_in
    rotated = refresh(client, tokens["refresh_token"]).json()

    reuse = refresh(client, tokens["refresh_token"])

    assert reuse.status_code == 401
    assert reuse.json()["code"] == "token_reused"
    # The legitimate newer token no longer works either.
    assert refresh(client, rotated["refresh_token"]).status_code == 401
    assert stored_token(db_session, rotated["refresh_token"]).revoked_at is not None


def test_unknown_tokens_are_rejected(client: TestClient) -> None:
    response = refresh(client, "rt_this-token-was-never-issued")

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"
    assert response.headers["www-authenticate"] == "Bearer"


def test_expired_tokens_are_rejected(
    client: TestClient, db_session: Session, signed_in: tuple[User, dict[str, Any]]
) -> None:
    _, tokens = signed_in
    stored_token(db_session, tokens["refresh_token"]).expires_at = datetime.now(UTC) - timedelta(
        minutes=1
    )
    db_session.flush()

    response = refresh(client, tokens["refresh_token"])

    assert response.status_code == 401
    assert response.json()["code"] == "token_expired"


def test_sessions_end_90_days_after_login(
    client: TestClient, db_session: Session, signed_in: tuple[User, dict[str, Any]]
) -> None:
    _, tokens = signed_in
    # Pretend the session began 89 days ago: one day is left, not the usual 30.
    stored_token(db_session, tokens["refresh_token"]).created_at = datetime.now(UTC) - timedelta(
        days=89
    )
    db_session.flush()

    response = refresh(client, tokens["refresh_token"])

    assert response.status_code == 200
    assert response.json()["refresh_expires_in"] == pytest.approx(24 * 60 * 60, abs=60)


def test_disabled_users_cannot_refresh(
    client: TestClient, db_session: Session, signed_in: tuple[User, dict[str, Any]]
) -> None:
    user, tokens = signed_in
    user.is_active = False
    db_session.flush()

    assert refresh(client, tokens["refresh_token"]).status_code == 401


def test_the_refresh_token_is_required(client: TestClient) -> None:
    assert refresh(client, "").status_code == 422
