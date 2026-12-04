"""/api/v1/goals and contributions (T-302, docs/API_DOCUMENTATION.md §3.9)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import GoalContribution, SavingsGoal, User
from tests.auth_support import bearer, sign_in

pytestmark = pytest.mark.integration

URL = "/api/v1/goals"


class Saver:
    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])

    def create(self, **body: Any) -> Any:
        payload = {"name": "Emergency fund", "target_amount": "100000.00", **body}
        return self.client.post(URL, headers=self.headers, json=payload)

    def goal(self, **body: Any) -> dict[str, Any]:
        response = self.create(**body)
        assert response.status_code == 201, response.text
        result: dict[str, Any] = response.json()
        return result

    def contribute(self, goal_id: str, amount: str, **body: Any) -> Any:
        payload = {"amount": amount, "contributed_on": "2026-11-30", **body}
        return self.client.post(
            f"{URL}/{goal_id}/contributions", headers=self.headers, json=payload
        )

    def get(self, goal_id: str) -> dict[str, Any]:
        result: dict[str, Any] = self.client.get(f"{URL}/{goal_id}", headers=self.headers).json()
        return result


@pytest.fixture
def saver(client: TestClient, user_factory: Callable[..., User]) -> Saver:
    return Saver(client, user_factory())


def test_a_new_goal_starts_empty_in_the_base_currency(saver: Saver) -> None:
    response = saver.create(target_date="2027-06-30", icon="savings", color="#1e88e5")

    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "Emergency fund",
        "target_amount": "100000.00",
        "currency": "INR",
        "target_date": "2027-06-30",
        "icon": "savings",
        "color": "#1E88E5",
        "status": "active",
        "achieved_at": None,
        "saved": "0.00",
        "remaining": "100000.00",
        "percent": "0.00",
    }


def test_contributions_add_up_and_report_progress(saver: Saver) -> None:
    goal = saver.goal()
    saver.contribute(goal["id"], "30000.00")

    response = saver.contribute(goal["id"], "2500.00", note="November savings")

    assert response.status_code == 201
    body = response.json()
    assert body["amount"] == "2500.00"
    assert body["note"] == "November savings"
    assert body["goal_progress"] == {
        "saved": "32500.00",
        "target": "100000.00",
        "percent": "32.50",
        "status": "active",
    }
    assert saver.get(goal["id"])["remaining"] == "67500.00"


def test_reaching_the_target_achieves_the_goal_and_a_withdrawal_reopens_it(
    saver: Saver,
) -> None:
    goal = saver.goal(target_amount="1000.00")

    reached = saver.contribute(goal["id"], "1200.00").json()["goal_progress"]
    assert (reached["status"], reached["percent"]) == ("achieved", "120.00")
    achieved = saver.get(goal["id"])
    assert achieved["achieved_at"] is not None
    assert achieved["remaining"] == "0.00"

    withdrawn = saver.contribute(goal["id"], "-500.00").json()["goal_progress"]
    assert (withdrawn["status"], withdrawn["saved"]) == ("active", "700.00")
    assert saver.get(goal["id"])["achieved_at"] is None


def test_raising_the_target_reopens_an_achieved_goal(saver: Saver) -> None:
    goal = saver.goal(target_amount="1000.00")
    saver.contribute(goal["id"], "1000.00")

    updated = saver.client.patch(
        f"{URL}/{goal['id']}", headers=saver.headers, json={"target_amount": "5000.00"}
    ).json()

    assert (updated["status"], updated["percent"]) == ("active", "20.00")


def test_a_withdrawal_cannot_take_savings_below_zero(saver: Saver) -> None:
    goal = saver.goal()
    saver.contribute(goal["id"], "100.00")

    response = saver.contribute(goal["id"], "-100.01")

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "amount"
    assert saver.get(goal["id"])["saved"] == "100.00"


def test_pause_cancel_and_reactivate(saver: Saver) -> None:
    goal = saver.goal()
    url = f"{URL}/{goal['id']}"

    paused = saver.client.patch(url, headers=saver.headers, json={"status": "paused"}).json()
    assert paused["status"] == "paused"
    assert saver.contribute(goal["id"], "10.00").status_code == 201  # paused can still save

    saver.client.patch(url, headers=saver.headers, json={"status": "cancelled"})
    cancelled = saver.contribute(goal["id"], "10.00")
    assert cancelled.status_code == 422
    assert "cancelled" in cancelled.json()["detail"]

    active = saver.client.patch(url, headers=saver.headers, json={"status": "active"}).json()
    assert active["status"] == "active"
    assert saver.contribute(goal["id"], "10.00").status_code == 201


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"name": ""}, "name"),
        ({"name": "x" * 101}, "name"),
        ({"target_amount": "0"}, "target_amount"),
        ({"target_amount": 1000}, "target_amount"),
        ({"color": "blue"}, "color"),
        ({"icon": "Not valid"}, "icon"),
        ({"status": "achieved"}, "status"),  # set by the server only
        ({"currency": "USD"}, "currency"),
    ],
)
def test_invalid_goals_are_rejected(saver: Saver, body: dict[str, Any], field: str) -> None:
    response = saver.create(**body)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


@pytest.mark.parametrize(
    ("amount", "extra", "field"),
    [
        ("0.00", {}, "amount"),
        ("10.005", {}, "amount"),
        ("abc", {}, "amount"),
        ("10.00", {"note": "x" * 201}, "note"),
        ("10.00", {"user_id": str(uuid.uuid4())}, "user_id"),  # not accepted
    ],
)
def test_invalid_contributions_are_rejected(
    saver: Saver, amount: str, extra: dict[str, Any], field: str
) -> None:
    goal = saver.goal()

    response = saver.contribute(goal["id"], amount, **extra)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


def test_a_contribution_cannot_be_dated_in_the_future(saver: Saver) -> None:
    goal = saver.goal()
    future = (datetime.now(UTC) + timedelta(days=5)).date().isoformat()

    response = saver.contribute(goal["id"], "10.00", contributed_on=future)

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "contributed_on"


def test_contributions_are_listed_newest_first(saver: Saver) -> None:
    goal = saver.goal()
    saver.contribute(goal["id"], "100.00", contributed_on="2026-10-01")
    saver.contribute(goal["id"], "200.00", contributed_on="2026-11-01")
    saver.contribute(goal["id"], "-50.00", contributed_on="2026-11-15")

    items = saver.client.get(f"{URL}/{goal['id']}/contributions", headers=saver.headers).json()[
        "items"
    ]

    assert [i["amount"] for i in items] == ["-50.00", "200.00", "100.00"]
    assert {i["goal_id"] for i in items} == {goal["id"]}


def test_goals_are_listed_active_first_and_deleted_ones_disappear(saver: Saver) -> None:
    paused = saver.goal(name="Paused")
    saver.client.patch(f"{URL}/{paused['id']}", headers=saver.headers, json={"status": "paused"})
    saver.goal(name="Active")
    gone = saver.goal(name="Gone")

    assert saver.client.delete(f"{URL}/{gone['id']}", headers=saver.headers).status_code == 204

    names = [g["name"] for g in saver.client.get(URL, headers=saver.headers).json()["items"]]
    assert names == ["Active", "Paused"]
    assert saver.client.get(f"{URL}/{gone['id']}", headers=saver.headers).status_code == 404
    assert saver.contribute(gone["id"], "10.00").status_code == 404


def test_savings_are_not_spending(saver: Saver) -> None:
    goal = saver.goal()
    saver.contribute(goal["id"], "5000.00")

    totals = saver.client.get("/api/v1/transactions", headers=saver.headers).json()["totals"]

    assert totals == {"income": "0.00", "expense": "0.00"}  # D-17


def test_the_database_rejects_another_users_goal_and_zero_amounts(
    db_session: Session, user_factory: Callable[..., User]
) -> None:
    asha, ravi = user_factory(), user_factory()
    goal = SavingsGoal(user_id=asha.id, name="Trip", target_amount=1000, currency="INR")
    db_session.add(goal)
    db_session.flush()

    db_session.add(
        GoalContribution(
            user_id=ravi.id, goal_id=goal.id, amount=10, contributed_on=datetime.now(UTC).date()
        )
    )
    with pytest.raises(IntegrityError, match="goal_contributions_user_id_goal_id_fk"):
        db_session.flush()


def test_deleting_a_user_deletes_their_goals_and_contributions(
    saver: Saver, db_session: Session
) -> None:
    goal = saver.goal()
    saver.contribute(goal["id"], "10.00")

    db_session.delete(saver.user)
    db_session.flush()

    assert db_session.scalars(select(SavingsGoal)).all() == []
    assert db_session.scalars(select(GoalContribution)).all() == []


def test_a_contribution_can_be_removed(saver: Saver) -> None:
    goal = saver.goal(target_amount="100.00")
    first = saver.contribute(goal["id"], "100.00").json()
    assert saver.get(goal["id"])["status"] == "achieved"

    url = f"{URL}/{goal['id']}/contributions/{first['id']}"
    assert saver.client.delete(url, headers=saver.headers).status_code == 204

    after = saver.get(goal["id"])
    assert (after["saved"], after["status"]) == ("0.00", "active")
    assert saver.client.delete(url, headers=saver.headers).status_code == 404


def test_removing_a_deposit_cannot_leave_savings_below_zero(saver: Saver) -> None:
    goal = saver.goal()
    deposit = saver.contribute(goal["id"], "100.00").json()
    saver.contribute(goal["id"], "-80.00")

    response = saver.client.delete(
        f"{URL}/{goal['id']}/contributions/{deposit['id']}", headers=saver.headers
    )

    assert response.status_code == 422
    assert saver.get(goal["id"])["saved"] == "20.00"
