"""POST /api/v1/auth/logout and /logout-all (T-103, docs/SECURITY.md §3.3)."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.models import User
from tests.auth_support import LOGOUT_ALL_URL, LOGOUT_URL, REFRESH_URL, bearer, sign_in

pytestmark = pytest.mark.integration


def can_refresh(client: TestClient, refresh_token: str) -> bool:
    return client.post(REFRESH_URL, json={"refresh_token": refresh_token}).status_code == 200


def test_logout_ends_only_the_current_session(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    phone = sign_in(client, user, device_name="Phone")
    laptop = sign_in(client, user, device_name="Laptop")

    response = client.post(LOGOUT_URL, headers=bearer(phone["access_token"]))

    assert response.status_code == 204
    assert response.content == b""
    assert not can_refresh(client, phone["refresh_token"])
    assert can_refresh(client, laptop["refresh_token"])


def test_logout_all_ends_every_session(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    phone = sign_in(client, user, device_name="Phone")
    laptop = sign_in(client, user, device_name="Laptop")

    response = client.post(LOGOUT_ALL_URL, headers=bearer(phone["access_token"]))

    assert response.status_code == 204
    assert not can_refresh(client, phone["refresh_token"])
    assert not can_refresh(client, laptop["refresh_token"])


def test_logout_does_not_affect_other_users(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    mine = sign_in(client, user_factory())
    theirs = sign_in(client, user_factory())

    client.post(LOGOUT_ALL_URL, headers=bearer(mine["access_token"]))

    assert can_refresh(client, theirs["refresh_token"])


@pytest.mark.parametrize("url", [LOGOUT_URL, LOGOUT_ALL_URL])
def test_logout_requires_an_access_token(client: TestClient, url: str) -> None:
    response = client.post(url)

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("url", [LOGOUT_URL, LOGOUT_ALL_URL])
def test_logout_responses_are_not_cached(
    client: TestClient, user_factory: Callable[..., User], url: str
) -> None:
    tokens = sign_in(client, user_factory())

    response = client.post(url, headers=bearer(tokens["access_token"]))

    assert response.status_code == 204
    assert response.headers["cache-control"] == "no-store"
    assert response.content == b""
