"""Password hashing, verification and policy (T-102, docs/SECURITY.md §2)."""

import hashlib

import pytest
from argon2 import PasswordHasher, Type

from app.core.security import (
    COMMON_PASSWORDS_FILE,
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    PasswordPolicyError,
    check_password_policy,
    hash_password,
    is_common_password,
    password_needs_rehash,
    verify_dummy_password,
    verify_password,
)

# Documented in app/data/README.md; update both together when refreshing the list.
COMMON_PASSWORDS_SHA256 = "07f876a616f08fb2cc5c3e0ce04e4a6d1123380580472b0997baebc4e8226977"

PASSWORD = "correct horse battery staple"


@pytest.fixture(scope="module")
def stored_hash() -> str:
    """Hashing is deliberately slow, so hash once for the module."""
    return hash_password(PASSWORD)


def test_hashes_use_argon2id_with_the_documented_parameters(stored_hash: str) -> None:
    assert stored_hash.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
    assert PASSWORD not in stored_hash


def test_the_correct_password_verifies(stored_hash: str) -> None:
    assert verify_password(stored_hash, PASSWORD) is True


@pytest.mark.parametrize("attempt", ["Correct horse battery staple", "", PASSWORD + " "])
def test_other_passwords_do_not_verify(stored_hash: str, attempt: str) -> None:
    assert verify_password(stored_hash, attempt) is False


@pytest.mark.parametrize("bad_hash", ["", "not-a-hash", "$argon2id$v=19$m=65536,t=3,p=1$broken"])
def test_corrupted_hashes_fail_closed(bad_hash: str) -> None:
    assert verify_password(bad_hash, PASSWORD) is False


def test_each_hash_has_its_own_salt() -> None:
    assert hash_password(PASSWORD) != hash_password(PASSWORD)


def test_equivalent_unicode_forms_match() -> None:
    composed = "café au lait 2026"  # é as one character
    decomposed = "café au lait 2026"  # e followed by a combining accent

    assert verify_password(hash_password(composed), decomposed) is True


def test_hashes_with_weaker_parameters_need_rehash(stored_hash: str) -> None:
    weaker = PasswordHasher(time_cost=1, memory_cost=8 * 1024, parallelism=1, type=Type.ID)

    assert password_needs_rehash(weaker.hash(PASSWORD)) is True
    assert password_needs_rehash(stored_hash) is False


def test_dummy_verification_runs_without_error() -> None:
    verify_dummy_password(PASSWORD)


@pytest.mark.parametrize(
    "password",
    [
        "plum4orbit",  # exactly the minimum length
        "z" * MAX_PASSWORD_LENGTH,
        "spaces are fine here",
        "पासवर्ड सुरक्षित है",  # any Unicode is allowed
        "no digits or symbols needed",
    ],
)
def test_policy_accepts_uncommon_passwords_of_allowed_length(password: str) -> None:
    assert len(password) >= MIN_PASSWORD_LENGTH
    check_password_policy(password)


@pytest.mark.parametrize(
    "password",
    [
        "qwertyuiop",
        "QWERTYUIOP",  # case does not help
        # Full-width letters (U+FF51 and on) normalise to the same password.
        "".join(chr(ord(letter) + 0xFEE0) for letter in "qwertyuiop"),
        "1q2w3e4r5t",
        "1234567890",
    ],
)
def test_policy_rejects_common_passwords(password: str) -> None:
    assert is_common_password(password)
    with pytest.raises(PasswordPolicyError, match="too common"):
        check_password_policy(password)


def test_common_password_list_is_unchanged() -> None:
    """The bundled list must match its documented source (app/data/README.md)."""
    assert hashlib.sha256(COMMON_PASSWORDS_FILE.read_bytes()).hexdigest() == (
        COMMON_PASSWORDS_SHA256
    )


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("a" * (MIN_PASSWORD_LENGTH - 1), "at least 10"),
        ("x" * (MAX_PASSWORD_LENGTH + 1), "at most 128"),
        ("", "at least 10"),
    ],
)
def test_policy_rejects_passwords_outside_the_length_limits(password: str, message: str) -> None:
    with pytest.raises(PasswordPolicyError, match=message):
        check_password_policy(password)


def test_policy_counts_length_after_normalisation() -> None:
    # "ﬃ" (one ligature character) normalises to "ffi" (three characters) under NFKC.
    check_password_policy("ﬃ" * 4)  # 4 characters typed, 12 after normalisation
