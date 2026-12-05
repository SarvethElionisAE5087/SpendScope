"""Terms acceptance and the 18+ confirmation (T-407), and erasing deleted items (T-409).

docs/legal/PRIVACY_NOTICE.md §6 and §11; docs/API_DOCUMENTATION.md §3.4b.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.legal import CURRENT_TERMS_VERSION
from app.models import Category, GoalContribution, SavingsGoal, Transaction, User
from app.services.retention_service import purge_deleted_items
from tests.auth_support import bearer, register_payload, sign_in

pytestmark = pytest.mark.integration

API = "/api/v1"


# --- Registration ---


@pytest.mark.parametrize("confirmed", [False, None, "yes"])
def test_registration_needs_the_adult_confirmation(client: TestClient, confirmed: Any) -> None:
    payload = register_payload(confirmed_adult=confirmed)
    if confirmed is None:
        del payload["confirmed_adult"]

    response = client.post(f"{API}/auth/register", json=payload)

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "confirmed_adult"


def test_registration_needs_the_current_terms(client: TestClient) -> None:
    response = client.post(
        f"{API}/auth/register", json=register_payload(accepted_terms_version="draft-2026-12")
    )

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "accepted_terms_version"


def test_registration_records_consent_and_age(client: TestClient, db_session: Session) -> None:
    payload = register_payload()

    response = client.post(f"{API}/auth/register", json=payload)

    assert response.status_code == 201
    assert response.json()["user"]["accepted_current_terms"] is True
    user = db_session.scalars(select(User).where(User.email == payload["email"])).one()
    assert user.terms_version == CURRENT_TERMS_VERSION
    assert user.adult_confirmed_at is not None


# --- Accepting a new version ---


def test_an_older_acceptance_must_be_renewed(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory(terms_version="draft-2026-12", adult_confirmed_at=None)
    headers = bearer(sign_in(client, user)["access_token"])
    assert client.get(f"{API}/users/me", headers=headers).json()["accepted_current_terms"] is False

    response = client.post(
        f"{API}/users/me/terms",
        headers=headers,
        json={"version": CURRENT_TERMS_VERSION, "confirmed_adult": True},
    )

    assert response.status_code == 200
    assert response.json()["accepted_current_terms"] is True
    db_session.refresh(user)
    assert user.terms_version == CURRENT_TERMS_VERSION
    assert user.adult_confirmed_at is not None


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"version": "draft-2026-12", "confirmed_adult": True}, "version"),
        ({"version": CURRENT_TERMS_VERSION, "confirmed_adult": False}, "confirmed_adult"),
        ({"version": CURRENT_TERMS_VERSION}, "confirmed_adult"),
    ],
)
def test_accepting_needs_the_current_version_and_age(
    client: TestClient, user_factory: Callable[..., User], body: dict[str, Any], field: str
) -> None:
    user = user_factory(terms_version="draft-2026-12", adult_confirmed_at=None)
    headers = bearer(sign_in(client, user)["access_token"])

    response = client.post(f"{API}/users/me/terms", headers=headers, json=body)

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == field


# --- Erasing deleted items after 30 days ---


class Owner:
    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])

    def post(self, path: str, **body: Any) -> str:
        response = self.client.post(f"{API}/{path}", headers=self.headers, json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def delete(self, path: str) -> None:
        response = self.client.delete(f"{API}/{path}", headers=self.headers)
        assert response.status_code == 204, response.text


def count(db: Session, model: Any, **where: Any) -> int:
    statement = select(func.count()).select_from(model)
    for column, value in where.items():
        statement = statement.where(getattr(model, column) == value)
    return int(db.scalar(statement) or 0)


def test_deleted_items_are_erased_after_30_days(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    owner = Owner(client, user_factory())
    snacks_parent = owner.post("categories", name="Treats", kind="expense")
    snacks = owner.post("categories", name="Snacks", kind="expense", parent_id=snacks_parent)
    kept = owner.post(
        "transactions",
        type="expense",
        amount="10.00",
        occurred_on="2026-11-02",
        category_id=snacks,
    )
    gone = owner.post(
        "transactions",
        type="expense",
        amount="20.00",
        occurred_on="2026-11-03",
        category_id=snacks,
    )
    owner.delete(f"transactions/{gone}")
    goal = owner.post("goals", name="Trip", target_amount="1000.00")
    owner.post(f"goals/{goal}/contributions", amount="100.00", contributed_on="2026-11-30")
    owner.delete(f"goals/{goal}")
    db_session.expire_all()

    # Within 30 days nothing is erased: the rows are only hidden.
    assert (
        sum(purge_deleted_items(db_session, datetime.now(UTC) + timedelta(days=29)).values()) == 0
    )

    removed = purge_deleted_items(db_session, datetime.now(UTC) + timedelta(days=31))

    assert removed["transactions"] == 1
    assert removed["savings_goals"] == 1
    assert removed["goal_contributions"] == 1, "a deleted goal takes its contributions"
    db_session.expire_all()
    assert count(db_session, Transaction, id=gone) == 0
    assert count(db_session, Transaction, id=kept) == 1
    assert count(db_session, SavingsGoal, user_id=owner.user.id) == 0
    assert count(db_session, GoalContribution, user_id=owner.user.id) == 0


def test_a_deleted_category_still_in_use_waits(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    owner = Owner(client, user_factory())
    old = owner.post("categories", name="Old", kind="expense")
    unused = owner.post("categories", name="Unused", kind="expense")
    spend = owner.post(
        "transactions", type="expense", amount="5.00", occurred_on="2026-11-02", category_id=old
    )
    owner.delete(f"transactions/{spend}")
    owner.delete(f"categories/{old}")  # allowed: its only transaction is deleted
    owner.delete(f"categories/{unused}")
    db_session.expire_all()

    removed = purge_deleted_items(db_session, datetime.now(UTC) + timedelta(days=31))

    # The transaction goes first in the same run, then the category it pointed to.
    assert removed["transactions"] == 1
    assert removed["categories"] == 2
    assert count(db_session, Category, user_id=owner.user.id, name="Old") == 0


def test_the_purge_leaves_other_users_alone(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    asha, ravi = Owner(client, user_factory()), Owner(client, user_factory())
    spend = asha.post("transactions", type="income", amount="5.00", occurred_on="2026-11-02")
    asha.delete(f"transactions/{spend}")
    ravi.post("transactions", type="income", amount="7.00", occurred_on="2026-11-02")

    purge_deleted_items(db_session, datetime.now(UTC) + timedelta(days=31))

    assert count(db_session, Transaction, user_id=asha.user.id) == 0
    assert count(db_session, Transaction, user_id=ravi.user.id) == 1
