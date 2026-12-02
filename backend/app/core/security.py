"""Password hashing and verification with Argon2id (decision D-06, docs/SECURITY.md §2).

Passwords are normalised to Unicode NFKC before hashing and verifying, so the same password
typed with different Unicode forms still matches. Hashes are stored in the PHC string format
(`$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>`), which carries its own salt and parameters.
Passwords are never logged or returned.
"""

import unicodedata
from functools import cache
from pathlib import Path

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
