"""Profiles, notification preferences and refresh tokens (T-101, docs/DATABASE.md)."""

import hashlib
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import NotificationPreferences, RefreshToken, User, UserFinancialProfile

pytestmark = pytest.mark.integration

EXPECTED_NOTIFICATION_DEFAULTS = {
    "email_enabled": True,
    "in_app_enabled": True,
    "budget_alerts": True,
    "recurring_reminders": True,
    "goal_milestones": True,
    # Report and marketing emails are opt-in.
    "monthly_report_email": False,
    "weekly_summary_email": False,
    "product_updates": False,
    "quiet_hours_start": None,
    "quiet_hours_end": None,
}


def make_token(user: User, **overrides: object) -> RefreshToken:
    values: dict[str, object] = {
        "user_id": user.id,
        "family_id": uuid.uuid4(),
        "token_hash": hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
        "expires_at": datetime.now(UTC) + timedelta(days=30),
        **overrides,
    }
    return RefreshToken(**values)


def test_profile_defaults_to_the_india_market(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    profile = UserFinancialProfile(user_id=user_factory().id)
    db_session.add(profile)
    db_session.flush()

    assert (profile.base_currency, profile.time_zone, profile.locale) == (
        "INR",
        "Asia/Kolkata",
        "en-IN",
    )
    assert profile.ai_assistant_enabled is False
    assert profile.employment_type is None
    assert profile.household_size is None


def test_a_user_has_at_most_one_profile(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    db_session.add(UserFinancialProfile(user_id=user.id))
    db_session.flush()

    db_session.add(UserFinancialProfile(user_id=user.id))
    with pytest.raises(IntegrityError, match="user_financial_profiles_pkey"):
        db_session.flush()


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"employment_type": "astronaut"}, "user_financial_profiles_employment_type_ck"),
        ({"household_size": 0}, "user_financial_profiles_household_size_ck"),
        ({"household_size": 51}, "user_financial_profiles_household_size_ck"),
    ],
)
def test_profile_check_constraints(
    user_factory: Callable[..., User],
    db_session: Session,
    values: dict[str, object],
    constraint: str,
) -> None:
    db_session.add(UserFinancialProfile(user_id=user_factory().id, **values))

    with pytest.raises(IntegrityError, match=constraint):
        db_session.flush()


def test_notification_preferences_defaults(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    prefs = NotificationPreferences(user_id=user_factory().id)
    db_session.add(prefs)
    db_session.flush()

    settings = {name: getattr(prefs, name) for name in EXPECTED_NOTIFICATION_DEFAULTS}
    assert settings == EXPECTED_NOTIFICATION_DEFAULTS


def test_refresh_token_hashes_are_unique(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    first = make_token(user)
    db_session.add(first)
    db_session.flush()

    db_session.add(make_token(user, token_hash=first.token_hash))
    with pytest.raises(IntegrityError, match="refresh_tokens_token_hash_uq"):
        db_session.flush()


def test_rows_must_belong_to_an_existing_user(db_session: Session) -> None:
    db_session.add(UserFinancialProfile(user_id=uuid.uuid4()))

    with pytest.raises(IntegrityError, match="user_financial_profiles_user_id_fk"):
        db_session.flush()


def test_deleting_a_user_deletes_their_account_rows(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    other = user_factory()
    for owner in (user, other):
        db_session.add_all(
            [
                UserFinancialProfile(user_id=owner.id),
                NotificationPreferences(user_id=owner.id),
                make_token(owner),
            ]
        )
    db_session.flush()

    db_session.delete(user)
    db_session.flush()
    db_session.expunge_all()

    for model in (UserFinancialProfile, NotificationPreferences, RefreshToken):
        remaining = db_session.scalars(select(model.user_id)).all()
        assert remaining == [other.id], model.__tablename__
    assert db_session.scalar(select(func.count()).select_from(User)) == 1
