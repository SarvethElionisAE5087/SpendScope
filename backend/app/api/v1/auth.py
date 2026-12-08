"""Authentication endpoints (T-103, T-110, docs/API_DOCUMENTATION.md §3.1 to §3.3b).

Registration and login are rate limited per client IP (T-105, app/core/rate_limit.py); wrong
current passwords in a password change are limited per account.
"""

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import CurrentAuth, DbSession, no_store
from app.core.config import get_settings
from app.core.errors import AuthenticationError, ValidationFailedError
from app.core.rate_limit import auth_rate_limits
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserRead,
)
from app.services import auth_service
from app.services.auth_service import IssuedTokens

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(no_store)])


def _jwt_secret() -> str:
    return get_settings().jwt_secret.get_secret_value()


def client_ip(request: Request, trusted_proxy_hops: int) -> str:
    """The address of the client, for the rate limits.

    With no proxy (0 hops) it is the connecting address. Behind N trusted proxies it is the
    N-th address from the right of X-Forwarded-For: the one our own proxy appended. Entries
    further left come from the client and could be forged to dodge the limits, so they are
    never used (T-404).
    """
    direct = request.client.host if request.client else "unknown"
    if trusted_proxy_hops == 0:
        return direct
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    forwarded = [part for part in forwarded if part]
    if len(forwarded) < trusted_proxy_hops:
        return direct
    return forwarded[-trusted_proxy_hops]


def _client_ip(request: Request) -> str:
    return client_ip(request, get_settings().trusted_proxy_hops)


def _token_pair(tokens: IssuedTokens) -> TokenPair:
    return TokenPair(
        access_token=tokens.access_token,
        expires_in=tokens.access_expires_in,
        refresh_token=tokens.refresh_token,
        refresh_expires_in=tokens.refresh_expires_in,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, db: DbSession) -> AuthResponse:
    """Create an account and sign it in. Asks only for email, password and display name.

    At most 3 attempts per minute per client IP, which slows mass sign-ups and probing
    which emails are registered.
    """
    auth_rate_limits.registration.hit(_client_ip(request))
    user, tokens = auth_service.register(
        db,
        email=body.email,
        password=body.password,
        display_name=body.display_name,
        device_name=body.device_name,
        terms_version=body.accepted_terms_version,
        jwt_secret=_jwt_secret(),
    )
    return AuthResponse(user=UserRead.from_user(user), tokens=_token_pair(tokens))


@router.post("/login")
def login(body: LoginRequest, request: Request, db: DbSession) -> AuthResponse:
    """Sign in. After 5 failures in a minute from one IP for one email, sign-in is paused.

    The pause is checked before the password, so a locked-out caller cannot keep guessing.
    """
    throttle_key = f"{_client_ip(request)}|{body.email}"
    auth_rate_limits.login_failures.check(throttle_key)
    try:
        user, tokens = auth_service.login(
            db,
            email=body.email,
            password=body.password,
            device_name=body.device_name,
            jwt_secret=_jwt_secret(),
        )
    except AuthenticationError as exc:
        if exc.code == "invalid_credentials":
            auth_rate_limits.login_failures.record_failure(throttle_key)
        raise
    auth_rate_limits.login_failures.record_success(throttle_key)
    return AuthResponse(user=UserRead.from_user(user), tokens=_token_pair(tokens))


@router.post("/refresh")
def refresh(body: RefreshRequest, db: DbSession) -> TokenPair:
    """Exchange a refresh token for a new pair. The old refresh token stops working."""
    tokens = auth_service.refresh(db, refresh_token=body.refresh_token, jwt_secret=_jwt_secret())
    return _token_pair(tokens)


# The 204 routes return None so FastAPI builds the response and keeps the headers set by
# dependencies (Cache-Control: no-store); a returned Response object would drop them.
@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(auth: CurrentAuth, db: DbSession) -> None:
    """Sign out this session. Its refresh token stops working immediately."""
    auth_service.logout(db, user_id=auth.user.id, session_id=auth.session_id)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_all(auth: CurrentAuth, db: DbSession) -> None:
    """Sign out every session of this user, on every device."""
    auth_service.logout_all(db, user_id=auth.user.id)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: ChangePasswordRequest, auth: CurrentAuth, db: DbSession) -> None:
    """Change the password. Other sessions are signed out; this one stays signed in.

    After 5 wrong current passwords in a minute the account's password changes are paused,
    as for login, so a stolen access token cannot be used to guess the password.
    """
    throttle_key = str(auth.user.id)
    auth_rate_limits.change_password_failures.check(throttle_key)
    try:
        auth_service.change_password(
            db,
            user=auth.user,
            session_id=auth.session_id,
            current_password=body.current_password,
            new_password=body.new_password,
        )
    except ValidationFailedError as exc:
        if exc.code == auth_service.WRONG_PASSWORD_CODE:
            auth_rate_limits.change_password_failures.record_failure(throttle_key)
        raise
    auth_rate_limits.change_password_failures.record_success(throttle_key)
