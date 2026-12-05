"""Builders for test data. Objects are flushed inside the test's rolled-back session."""

from datetime import UTC, datetime
from functools import cache
from itertools import count
from typing import Any

from sqlalchemy.orm import Session

from app.core.legal import CURRENT_TERMS_VERSION
from app.core.security import hash_password
from app.models import User

# Every factory user has this password, so tests can log in as them.
TEST_PASSWORD = "test-password-not-secret"

_sequence = count(1)


@cache
def _test_password_hash() -> str:
    """Argon2id is deliberately slow (about 0.1 to 0.5 s), so hash the shared password once."""
    return hash_password(TEST_PASSWORD)


def make_user(session: Session, **overrides: Any) -> User:
    """Create a valid user with unique defaults; pass column values to override them."""
    number = next(_sequence)
    values: dict[str, Any] = {
        "email": f"user{number}@example.test",
        "display_name": f"Test User {number}",
        "password_hash": _test_password_hash(),
        "terms_version": CURRENT_TERMS_VERSION,
        "terms_accepted_at": datetime.now(UTC),
        "adult_confirmed_at": datetime.now(UTC),
        **overrides,
    }
    user = User(**values)
    session.add(user)
    session.flush()
    return user
