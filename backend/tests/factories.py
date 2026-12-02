"""Builders for test data. Objects are flushed inside the test's rolled-back session."""

from itertools import count
from typing import Any

from sqlalchemy.orm import Session

from app.models import User

# Not an Argon2id hash: password hashing arrives with T-102. No password can match it, so
# factory users cannot log in until the factory hashes a known test password.
PLACEHOLDER_PASSWORD_HASH = "test-only-not-a-password-hash"

_sequence = count(1)


def make_user(session: Session, **overrides: Any) -> User:
    """Create a valid user with unique defaults; pass column values to override them."""
    number = next(_sequence)
    values: dict[str, Any] = {
        "email": f"user{number}@example.test",
        "display_name": f"Test User {number}",
        "password_hash": PLACEHOLDER_PASSWORD_HASH,
        **overrides,
    }
    user = User(**values)
    session.add(user)
    session.flush()
    return user
