"""Registration, login, token refresh, logout and password change (docs/SECURITY.md §2, §3).

The service owns its transactions: each public function commits on success. Errors are
AppError subclasses, which the API turns into problem+json responses.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AuthenticationError, ConflictError, ValidationFailedError
from app.core.legal import CURRENT_TERMS_VERSION
from app.core.security import (
    ACCESS_TOKEN_LIFETIME,
    REFRESH_SESSION_MAX_AGE,
    REFRESH_TOKEN_LIFETIME,
    PasswordPolicyError,
    check_password_policy,
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.models import RefreshToken, User
from app.repositories import refresh_token_repository, user_repository
from app.services import category_service
from app.utils.ids import new_id

logger = logging.getLogger(__name__)

_EMAIL_UNIQUE_INDEX = "users_email_lower_uq"

# Error code for a wrong current password, so the API can count it towards the lockout.
WRONG_PASSWORD_CODE = "wrong_password"  # noqa: S105  (an error code, not a password)


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    access_expires_in: int
    refresh_token: str
    refresh_expires_in: int


def _invalid_credentials() -> AuthenticationError:
    # One answer for unknown email, wrong password and disabled account, so a caller
    # cannot tell which emails are registered.
    return AuthenticationError(
        "Invalid email or password.", code="invalid_credentials", title="Invalid email or password"
    )


def _email_taken() -> ConflictError:
    return ConflictError("An account with this email already exists.", code="email_taken")


# An account stays restorable this long after its owner asks to delete it (T-402).
DELETION_GRACE = timedelta(days=30)


def can_sign_in(user: User) -> bool:
    """Disabled accounts and accounts awaiting deletion cannot sign in or use tokens."""
    return user.is_active and user.deletion_requested_at is None


def _issue_tokens(
    db: Session,
    user: User,
    *,
    session_id: uuid.UUID,
    session_started_at: datetime,
    device_name: str | None,
    now: datetime,
    jwt_secret: str,
) -> IssuedTokens:
    """Add a new refresh token to the session and sign a matching access token."""
    refresh_token = new_refresh_token()
    # 30 days from now, but never past the session's 90-day limit (SECURITY.md §3.1).
    expires_at = min(now + REFRESH_TOKEN_LIFETIME, session_started_at + REFRESH_SESSION_MAX_AGE)
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=session_id,
            token_hash=hash_refresh_token(refresh_token),
            device_name=device_name,
            expires_at=expires_at,
        )
    )
    return IssuedTokens(
        access_token=create_access_token(user.id, session_id, secret=jwt_secret, now=now),
        access_expires_in=int(ACCESS_TOKEN_LIFETIME.total_seconds()),
        refresh_token=refresh_token,
        refresh_expires_in=int((expires_at - now).total_seconds()),
    )


def _start_session(
    db: Session, user: User, device_name: str | None, now: datetime, jwt_secret: str
) -> IssuedTokens:
    return _issue_tokens(
        db,
        user,
        session_id=new_id(),
        session_started_at=now,
        device_name=device_name,
        now=now,
        jwt_secret=jwt_secret,
    )


def register(
    db: Session,
    *,
    email: str,
    password: str,
    display_name: str,
    device_name: str | None,
    terms_version: str,
    jwt_secret: str,
) -> tuple[User, IssuedTokens]:
    """Create an account with an empty profile, default preferences and the default
    categories (D-04), and sign it in.

    Records which version of the terms and privacy notice the user accepted, with the
    server's time of acceptance (consent record, docs/DATABASE.md §4.1).
    """
    try:
        check_password_policy(password)
    except PasswordPolicyError as exc:
        raise ValidationFailedError(
            "The password does not meet the password rules.",
            errors=[{"field": "password", "message": str(exc)}],
        ) from exc
    if user_repository.get_by_email(db, email) is not None:
        raise _email_taken()

    if terms_version != CURRENT_TERMS_VERSION:
        message = "Please accept the current terms of use and privacy notice."
        raise ValidationFailedError(
            message, errors=[{"field": "accepted_terms_version", "message": message}]
        )
    now = datetime.now(UTC)
    user = User(
        id=new_id(),
        email=email.lower(),
        password_hash=hash_password(password),
        display_name=display_name,
        last_login_at=now,
        terms_version=terms_version,
        terms_accepted_at=now,
        adult_confirmed_at=now,
    )
    try:
        user_repository.add_with_defaults(db, user)
    except IntegrityError as exc:
        # Another registration with the same email got there first.
        db.rollback()
        if _EMAIL_UNIQUE_INDEX in str(exc.orig):
            raise _email_taken() from exc
        raise
    category_service.create_default_categories(db, user.id)
    tokens = _start_session(db, user, device_name, now, jwt_secret)
    db.commit()
    return user, tokens


def login(
    db: Session, *, email: str, password: str, device_name: str | None, jwt_secret: str
) -> tuple[User, IssuedTokens]:
    """Check the password and start a new session (one per login and device)."""
    user = user_repository.get_by_email(db, email)
    if user is None:
        verify_dummy_password(password)  # same time as a real check (SECURITY.md §2)
        raise _invalid_credentials()
    if not verify_password(user.password_hash, password):
        raise _invalid_credentials()
    requested = user.deletion_requested_at
    if requested is not None and user.is_active and datetime.now(UTC) < requested + DELETION_GRACE:
        # Signing in during the deletion grace period cancels the deletion (T-402).
        user.deletion_requested_at = None
        logger.info("Account deletion cancelled by signing in", extra={"user_id": str(user.id)})
    if not can_sign_in(user):
        raise _invalid_credentials()

    now = datetime.now(UTC)
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = now
    tokens = _start_session(db, user, device_name, now, jwt_secret)
    db.commit()
    return user, tokens


def refresh(db: Session, *, refresh_token: str, jwt_secret: str) -> IssuedTokens:
    """Rotate a refresh token: retire it and issue a new pair in the same session.

    Presenting a token that was already rotated means it may have been copied, so the whole
    session is revoked and the user must sign in again (SECURITY.md §3.3).
    """
    now = datetime.now(UTC)
    stored = refresh_token_repository.get_by_hash_for_update(db, hash_refresh_token(refresh_token))
    if stored is None or stored.revoked_at is not None:
        raise AuthenticationError("The refresh token is not valid.")
    if stored.used_at is not None:
        refresh_token_repository.revoke_session(db, stored.user_id, stored.family_id, now)
        db.commit()
        raise AuthenticationError(
            "This refresh token was already used. The session has been signed out.",
            code="token_reused",
        )
    if stored.expires_at <= now:
        raise AuthenticationError("The refresh token has expired.", code="token_expired")
    user = user_repository.get_by_id(db, stored.user_id)
    if user is None or not can_sign_in(user):
        raise AuthenticationError("The refresh token is not valid.")

    stored.used_at = now
    tokens = _issue_tokens(
        db,
        user,
        session_id=stored.family_id,
        session_started_at=refresh_token_repository.session_started_at(
            db, user.id, stored.family_id
        ),
        device_name=stored.device_name,
        now=now,
        jwt_secret=jwt_secret,
    )
    db.commit()
    return tokens


def logout(db: Session, *, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
    """Revoke the current session. Its access token stays valid until it expires (15 min)."""
    refresh_token_repository.revoke_session(db, user_id, session_id, datetime.now(UTC))
    db.commit()


def logout_all(db: Session, *, user_id: uuid.UUID) -> None:
    """Revoke every session of the user, on every device."""
    refresh_token_repository.revoke_all_sessions(db, user_id, datetime.now(UTC))
    db.commit()


def change_password(
    db: Session,
    *,
    user: User,
    session_id: uuid.UUID,
    current_password: str,
    new_password: str,
) -> None:
    """Replace the password after checking the current one (T-110).

    Every other session is revoked, so a device that knew the old password is signed out
    when its access token expires (at most 15 minutes). The session that made the change
    stays signed in.
    """
    if not verify_password(user.password_hash, current_password):
        message = "The current password is incorrect."
        raise ValidationFailedError(
            message,
            code=WRONG_PASSWORD_CODE,
            errors=[{"field": "current_password", "message": message}],
        )
    try:
        check_password_policy(new_password)
    except PasswordPolicyError as exc:
        raise ValidationFailedError(
            "The new password does not meet the password rules.",
            errors=[{"field": "new_password", "message": str(exc)}],
        ) from exc
    if verify_password(user.password_hash, new_password):
        message = "Choose a password different from your current one."
        raise ValidationFailedError(message, errors=[{"field": "new_password", "message": message}])

    user.password_hash = hash_password(new_password)
    refresh_token_repository.revoke_other_sessions(db, user.id, session_id, datetime.now(UTC))
    db.commit()
    # Security event (docs/SECURITY.md §8): the account, never the passwords.
    logger.info("Password changed; other sessions revoked", extra={"user_id": str(user.id)})
