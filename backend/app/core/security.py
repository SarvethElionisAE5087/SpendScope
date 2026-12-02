"""Passwords and tokens (decisions D-05 and D-06, docs/SECURITY.md §2 and §3).

Passwords are hashed with Argon2id after Unicode NFKC normalisation, so the same password
typed with different Unicode forms still matches. Hashes are stored in the PHC string format
(`$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>`), which carries its own salt and parameters.

Access tokens are short-lived JWTs signed with HS256. Refresh tokens are opaque random
strings; only their SHA-256 hash is stored. Passwords and tokens are never logged.
"""

import hashlib
import secrets
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

# SecLists' 100,000 most common breached passwords (MIT); provenance in app/data/README.md.
COMMON_PASSWORDS_FILE = (
    Path(__file__).resolve().parents[1] / "data" / "common_passwords_top_100000.txt"
)

# Starting parameters from SECURITY.md §2: 64 MiB memory, 3 passes, 1 lane. Set explicitly
# because the library's defaults may change. Tune so one hash takes about 250 to 500 ms on the
# production host; existing hashes are upgraded at login via password_needs_rehash().
_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


class PasswordPolicyError(ValueError):
    """The password does not meet the password policy. The message is safe to show."""


def normalize_password(password: str) -> str:
    return unicodedata.normalize("NFKC", password)


def _comparison_form(password: str) -> str:
    """Form used to compare against the common-password list: ignores case and Unicode form."""
    return normalize_password(password).casefold()


@cache
def _common_passwords() -> frozenset[str]:
    """Entries of the list that are long enough to pass the length rule, loaded on first use.

    Shorter entries (about 90% of the list) are already rejected by the length rule, so
    they are not kept in memory.
    """
    with COMMON_PASSWORDS_FILE.open(encoding="utf-8") as lines:
        entries = (line.rstrip("\r\n") for line in lines)
        return frozenset(
            _comparison_form(entry)
            for entry in entries
            if len(normalize_password(entry)) >= MIN_PASSWORD_LENGTH
        )


def is_common_password(password: str) -> bool:
    return _comparison_form(password) in _common_passwords()


def check_password_policy(password: str) -> None:
    """Raise PasswordPolicyError if the password is too short, too long or too common.

    Length is counted after normalisation. All characters are allowed, including spaces and
    Unicode, and there are no composition rules (SECURITY.md §2). Passwords from the list of
    the 100,000 most common breached passwords are rejected, ignoring case.
    """
    length = len(normalize_password(password))
    if length < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
    if length > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(f"Use at most {MAX_PASSWORD_LENGTH} characters.")
    if is_common_password(password):
        raise PasswordPolicyError(
            "This password is too common and easy to guess. Choose a different one."
        )


def hash_password(password: str) -> str:
    """Hash a password for storage. Check the policy first when the user chooses it."""
    return _hasher.hash(normalize_password(password))


def verify_password(password_hash: str, password: str) -> bool:
    """True if the password matches the stored hash. Never raises for bad input.

    The comparison runs in constant time inside the library. A corrupted or unsupported
    hash counts as a mismatch rather than an error, so login fails closed.
    """
    try:
        return _hasher.verify(password_hash, normalize_password(password))
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """True if the hash uses older parameters and should be replaced after a successful login."""
    return _hasher.check_needs_rehash(password_hash)


@cache
def _dummy_hash() -> str:
    return _hasher.hash("spendscope-dummy-password-for-timing")


def verify_dummy_password(password: str) -> None:
    """Spend the time of a real verification when no account matches the email.

    Without this, a fast "unknown email" response would reveal which emails are registered
    (SECURITY.md §2).
    """
    verify_password(_dummy_hash(), password)


# --- Tokens (docs/SECURITY.md §3) -------------------------------------------------------

ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME = timedelta(days=30)
# A login session can be refreshed for at most this long before the user signs in again.
REFRESH_SESSION_MAX_AGE = timedelta(days=90)
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "spendscope-api"
JWT_AUDIENCE = "spendscope-app"
JWT_CLOCK_SKEW = timedelta(seconds=30)
# Makes leaked refresh tokens easy to recognise in logs and secret scanners.
REFRESH_TOKEN_PREFIX = "rt_"  # noqa: S105  (public prefix, not a secret)
_REQUIRED_CLAIMS = ["iss", "aud", "sub", "type", "iat", "exp", "jti", "sid"]


class InvalidTokenError(Exception):
    """The token is missing, malformed, wrongly signed or not an access token."""


class ExpiredTokenError(InvalidTokenError):
    """The access token was valid but has expired; the client should refresh it."""


@dataclass(frozen=True)
class AccessTokenClaims:
    user_id: uuid.UUID
    # The login session (refresh-token family) the token was issued for.
    session_id: uuid.UUID


def create_access_token(
    user_id: uuid.UUID, session_id: uuid.UUID, *, secret: str, now: datetime | None = None
) -> str:
    """Sign a 15-minute access token. It holds no email, name or financial data."""
    issued_at = now or datetime.now(UTC)
    claims = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "sub": str(user_id),
        "type": "access",
        "iat": issued_at,
        "exp": issued_at + ACCESS_TOKEN_LIFETIME,
        "jti": secrets.token_hex(16),
        "sid": str(session_id),
    }
    return jwt.encode(claims, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, *, secret: str) -> AccessTokenClaims:
    """Verify an access token and return its claims.

    Only HS256 is accepted, so `alg: none` and algorithm switching are rejected. The
    signature, expiry, issuer, audience and token type are all checked, with 30 seconds of
    allowed clock difference.
    """
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            leeway=JWT_CLOCK_SKEW,
            options={"require": _REQUIRED_CLAIMS},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ExpiredTokenError from exc
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError from exc
    if payload["type"] != "access":
        raise InvalidTokenError
    try:
        return AccessTokenClaims(
            user_id=uuid.UUID(str(payload["sub"])), session_id=uuid.UUID(str(payload["sid"]))
        )
    except ValueError as exc:
        raise InvalidTokenError from exc


def new_refresh_token() -> str:
    """A random 256-bit refresh token. Give it to the client; store only its hash."""
    return REFRESH_TOKEN_PREFIX + secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """SHA-256 of the token as 64 hex characters, the form stored in `refresh_tokens`.

    A fast hash is enough here: the token is 256 random bits, so it cannot be guessed the
    way a password can.
    """
    return hashlib.sha256(token.encode()).hexdigest()
