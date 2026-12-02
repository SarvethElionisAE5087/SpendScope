"""The users table (docs/DATABASE.md §4.1) and the test user factory (T-007)."""

from collections.abc import Callable

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User

pytestmark = pytest.mark.integration


def test_factory_creates_a_valid_user_with_defaults(user_factory: Callable[..., User]) -> None:
    user = user_factory()

    assert user.id.version == 7
    assert user.email.endswith("@example.test")
    assert user.is_active is True
    assert user.email_verified_at is None
    assert user.onboarding_completed_at is None
    assert user.deletion_requested_at is None


def test_factory_users_get_unique_emails(user_factory: Callable[..., User]) -> None:
    assert user_factory().email != user_factory().email


def test_timestamps_are_set_by_the_database_in_utc(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    db_session.refresh(user)

    offset = user.created_at.utcoffset()
    assert offset is not None
    assert offset.total_seconds() == 0
    assert user.updated_at == user.created_at


def test_email_uniqueness_ignores_case(user_factory: Callable[..., User]) -> None:
    user_factory(email="asha@example.test")

    with pytest.raises(IntegrityError, match="users_email_lower_uq"):
        user_factory(email="ASHA@example.test")


@pytest.mark.parametrize("column", ["email", "display_name", "password_hash"])
def test_required_columns_cannot_be_null(user_factory: Callable[..., User], column: str) -> None:
    with pytest.raises(IntegrityError, match="not-null"):
        user_factory(**{column: None})
