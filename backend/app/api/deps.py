"""Shared FastAPI dependencies: database session and the authenticated user."""

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AuthenticationError
from app.core.rate_limit import auth_rate_limits
from app.core.security import ExpiredTokenError, InvalidTokenError, decode_access_token
from app.models import User
from app.repositories import user_repository
from app.services.auth_service import can_sign_in

DbSession = Annotated[Session, Depends(get_db)]

# auto_error=False: return None instead of FastAPI's own error, so every authentication
# failure uses the problem+json format.
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user: User
    # The login session (refresh-token family) the access token belongs to.
    session_id: uuid.UUID


def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: DbSession,
) -> AuthContext:
    """Require a valid access token (docs/SECURITY.md §3.2) and load its user."""
    if credentials is None:
        raise AuthenticationError("Authentication is required.")
    try:
        claims = decode_access_token(
            credentials.credentials, secret=get_settings().jwt_secret.get_secret_value()
        )
    except ExpiredTokenError as exc:
        raise AuthenticationError("The access token has expired.", code="token_expired") from exc
    except InvalidTokenError as exc:
        raise AuthenticationError("The access token is not valid.") from exc
    user = user_repository.get_by_id(db, claims.user_id)
    if user is None or not can_sign_in(user):
        raise AuthenticationError("The access token is not valid.")
    auth_rate_limits.per_user.hit(str(user.id))
    return AuthContext(user=user, session_id=claims.session_id)


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]


def get_current_user(auth: CurrentAuth) -> User:
    """The authenticated user, for endpoints that do not need the session ID.

    This is the `get_current_user` dependency of docs/SECURITY.md §3.5: an endpoint that
    takes `CurrentUser` (or `CurrentAuth`) rejects requests without a valid access token.
    """
    return auth.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def no_store(response: Response) -> None:
    """Responses with tokens or personal data must not be cached (docs/SECURITY.md §8)."""
    response.headers["Cache-Control"] = "no-store"
