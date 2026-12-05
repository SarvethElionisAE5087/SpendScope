"""Helpers for authentication tests."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.legal import CURRENT_TERMS_VERSION
from app.core.security import JWT_ALGORITHM, JWT_AUDIENCE, JWT_ISSUER
from app.models import User
from tests.factories import TEST_PASSWORD

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
LOGOUT_ALL_URL = "/api/v1/auth/logout-all"

# Long enough and not on the common-password list.
STRONG_PASSWORD = "violet kettle 47 river"

# Pass as a claim value to forge_access_token to leave that claim out.
OMIT = object()


def register_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "email": f"new-{uuid.uuid4().hex[:12]}@example.test",
        "password": STRONG_PASSWORD,
        "display_name": "Asha",
        "device_name": "Android - Pixel 7",
        "accepted_terms_version": CURRENT_TERMS_VERSION,
        "confirmed_adult": True,
    }
    payload.update(overrides)
    return payload


def sign_in(client: TestClient, user: User, device_name: str = "Test device") -> dict[str, Any]:
    """Log in as a factory user and return the `tokens` object."""
    response = client.post(
        LOGIN_URL,
        json={"email": user.email, "password": TEST_PASSWORD, "device_name": device_name},
    )
    assert response.status_code == 200, response.text
    tokens: dict[str, Any] = response.json()["tokens"]
    return tokens


def bearer(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def forge_access_token(
    user_id: uuid.UUID,
    *,
    secret: str | None = None,
    algorithm: str = JWT_ALGORITHM,
    **claim_overrides: Any,
) -> str:
    """Build an access token with chosen claims, to test what the API accepts."""
    now = datetime.now(UTC)
    claims: dict[str, Any] = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "jti": uuid.uuid4().hex,
        "sid": str(uuid.uuid4()),
    }
    for name, value in claim_overrides.items():
        if value is OMIT:
            claims.pop(name, None)
        else:
            claims[name] = value
    key = secret if secret is not None else get_settings().jwt_secret.get_secret_value()
    return jwt.encode(claims, key if algorithm != "none" else None, algorithm=algorithm)
