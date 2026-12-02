"""/api/v1/users/me and its profile (T-106, docs/API_DOCUMENTATION.md §3.4, §3.5)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1.users import router as users_router
from app.models import User, UserFinancialProfile
from app.models.profile import EMPLOYMENT_TYPES
from app.repositories import user_repository
from app.schemas.users import EmploymentType
from tests.auth_support import REGISTER_URL, bearer, register_payload, sign_in

pytestmark = pytest.mark.integration

ME_URL = "/api/v1/users/me"
PROFILE_URL = "/api/v1/users/me/profile"
ONBOARDING_URL = "/api/v1/users/me/onboarding/complete"

DEFAULT_PROFILE = {
    "base_currency": "INR",
    "time_zone": "Asia/Kolkata",
    "locale": "en-IN",
    "first_name": None,
    "last_name": None,
    "date_of_birth": None,
    "country_code": None,
    "occupation": None,
    "employment_type": None,
    "household_size": None,
    "dependents": None,
    "financial_goals_note": None,
    "ai_assistant_enabled": False,
}


@pytest.fixture
def signed_in(client: TestClient, user_factory: Callable[..., User]) -> tuple[User, dict[str, str]]:
    """A factory user and the Authorization header for them."""
    user = user_factory(display_name="Asha")
    return user, bearer(sign_in(client, user)["access_token"])


def test_me_returns_the_account_with_its_profile(client: TestClient) -> None:
    registered = client.post(REGISTER_URL, json=register_payload(email="asha@example.test"))
    headers = bearer(registered.json()["tokens"]["access_token"])

    response = client.get(ME_URL, headers=headers)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["id"] == registered.json()["user"]["id"]
    assert body["email"] == "asha@example.test"
    assert body["onboarding_completed"] is False
    assert body["profile"] == DEFAULT_PROFILE
    assert "password_hash" not in response.text
    assert "terms_version" not in body


def test_a_missing_profile_is_created_with_the_defaults(
    client: TestClient, signed_in: tuple[User, dict[str, str]], db_session: Session
) -> None:
    user, headers = signed_in  # factory users have no profile row
    assert db_session.get(UserFinancialProfile, user.id) is None

    response = client.get(ME_URL, headers=headers)

    assert response.json()["profile"] == DEFAULT_PROFILE
    assert db_session.get(UserFinancialProfile, user.id) is not None


def test_display_name_can_be_changed(
    client: TestClient, signed_in: tuple[User, dict[str, str]]
) -> None:
    _, headers = signed_in

    response = client.patch(ME_URL, headers=headers, json={"display_name": "  Asha R  "})

    assert response.status_code == 200
    assert response.json()["display_name"] == "Asha R"
    assert client.get(ME_URL, headers=headers).json()["display_name"] == "Asha R"


@pytest.mark.parametrize(
    "body",
    [
        {"display_name": ""},
        {"display_name": "   "},
        {"display_name": "x" * 101},
        {"display_name": "Asha\u0000"},
        {"display_name": None},
        {},
        {"display_name": "Asha", "email": "new@example.test"},  # email is not editable here
    ],
)
def test_invalid_display_names_are_rejected(
    client: TestClient, signed_in: tuple[User, dict[str, str]], body: dict[str, Any]
) -> None:
    _, headers = signed_in

    assert client.patch(ME_URL, headers=headers, json=body).status_code == 422


def test_profile_update_changes_only_the_fields_sent(
    client: TestClient, signed_in: tuple[User, dict[str, str]]
) -> None:
    _, headers = signed_in
    client.patch(PROFILE_URL, headers=headers, json={"occupation": "Teacher"})

    response = client.patch(
        PROFILE_URL,
        headers=headers,
        json={
            "base_currency": "usd",
            "time_zone": "Europe/London",
            "locale": "en-GB",
            "first_name": " Asha ",
            "date_of_birth": "1995-04-12",
            "country_code": "gb",
            "employment_type": "salaried",
            "household_size": 3,
            "dependents": 0,
            "financial_goals_note": "Save for a house.\nPay off the loan.",
        },
    )

    assert response.status_code == 200
    profile = response.json()
    assert profile["base_currency"] == "USD"  # normalised to upper case
    assert profile["country_code"] == "GB"
    assert profile["first_name"] == "Asha"
    assert profile["occupation"] == "Teacher"  # unchanged by the second request
    assert profile["financial_goals_note"] == "Save for a house.\nPay off the loan."
    assert client.get(PROFILE_URL, headers=headers).json() == profile


def test_null_clears_an_optional_field(
    client: TestClient, signed_in: tuple[User, dict[str, str]]
) -> None:
    _, headers = signed_in
    client.patch(PROFILE_URL, headers=headers, json={"occupation": "Teacher", "dependents": 2})

    response = client.patch(PROFILE_URL, headers=headers, json={"occupation": None})

    assert response.json()["occupation"] is None
    assert response.json()["dependents"] == 2


def test_an_empty_update_changes_nothing(
    client: TestClient, signed_in: tuple[User, dict[str, str]]
) -> None:
    _, headers = signed_in

    response = client.patch(PROFILE_URL, headers=headers, json={})

    assert response.status_code == 200
    assert response.json() == DEFAULT_PROFILE


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"base_currency": None}, "base_currency"),  # can be changed, not cleared
        ({"time_zone": None}, "time_zone"),
        ({"locale": None}, "locale"),
        ({"base_currency": "RUPEE"}, "base_currency"),
        ({"time_zone": "Mars/Olympus_Mons"}, "time_zone"),
        ({"locale": "english"}, "locale"),
        ({"country_code": "IND"}, "country_code"),
        ({"country_code": chr(0x131) + "n"}, "country_code"),  # dotless i would upper-case to "IN"
        ({"employment_type": "astronaut"}, "employment_type"),
        ({"household_size": 0}, "household_size"),
        ({"household_size": 51}, "household_size"),
        ({"dependents": -1}, "dependents"),
        ({"date_of_birth": "1899-12-31"}, "date_of_birth"),
        ({"first_name": "x" * 101}, "first_name"),
        ({"first_name": "Asha\u0007"}, "first_name"),
        ({"financial_goals_note": "x" * 1001}, "financial_goals_note"),
        ({"ai_assistant_enabled": True}, "ai_assistant_enabled"),  # consent flow only
        ({"user_id": "00000000-0000-7000-8000-000000000000"}, "user_id"),
    ],
)
def test_invalid_profile_updates_are_rejected(
    client: TestClient,
    signed_in: tuple[User, dict[str, str]],
    body: dict[str, Any],
    field: str,
) -> None:
    _, headers = signed_in

    response = client.patch(PROFILE_URL, headers=headers, json=body)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]
    assert client.get(PROFILE_URL, headers=headers).json() == DEFAULT_PROFILE


def test_a_future_birth_date_is_rejected(
    client: TestClient, signed_in: tuple[User, dict[str, str]]
) -> None:
    _, headers = signed_in
    tomorrow = (datetime.now(UTC) + timedelta(days=1)).date().isoformat()

    response = client.patch(PROFILE_URL, headers=headers, json={"date_of_birth": tomorrow})

    assert response.status_code == 422


def test_onboarding_can_be_completed_once(
    client: TestClient, signed_in: tuple[User, dict[str, str]]
) -> None:
    user, headers = signed_in

    first = client.post(ONBOARDING_URL, headers=headers)
    completed_at = user.onboarding_completed_at
    second = client.post(ONBOARDING_URL, headers=headers)

    assert first.status_code == 200
    assert first.json()["onboarding_completed"] is True
    assert second.json()["onboarding_completed"] is True
    assert completed_at is not None
    assert user.onboarding_completed_at == completed_at  # the original time is kept


def test_each_user_sees_and_changes_only_their_own_data(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    asha = bearer(sign_in(client, user_factory(display_name="Asha"))["access_token"])
    ravi = bearer(sign_in(client, user_factory(display_name="Ravi"))["access_token"])

    client.patch(PROFILE_URL, headers=asha, json={"occupation": "Teacher"})
    client.patch(ME_URL, headers=asha, json={"display_name": "Asha R"})

    ravi_me = client.get(ME_URL, headers=ravi).json()
    assert ravi_me["display_name"] == "Ravi"
    assert ravi_me["profile"]["occupation"] is None


def test_creating_the_default_profile_never_overwrites_an_existing_one(
    db_session: Session, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    profile = user_repository.add_default_profile(db_session, user.id)
    profile.occupation = "Teacher"
    db_session.flush()

    again = user_repository.add_default_profile(db_session, user.id)

    assert again is profile
    db_session.expire_all()  # read back from the database, not the session's copy
    stored = db_session.get(UserFinancialProfile, user.id)
    assert stored is not None
    assert stored.occupation == "Teacher"


def test_router_level_authentication_covers_every_users_route() -> None:
    assert any(
        dependency.dependency is get_current_user for dependency in users_router.dependencies
    )


def test_allowed_employment_types_match_the_database_constraint() -> None:
    assert set(get_args(EmploymentType)) == set(EMPLOYMENT_TYPES)
