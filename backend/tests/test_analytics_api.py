"""/api/v1/analytics (T-303, docs/API_DOCUMENTATION.md §3.10)."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.models import User
from app.services.analytics_service import add_months
from tests.auth_support import bearer, sign_in

pytestmark = pytest.mark.integration

API = "/api/v1"


class Person:
    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.headers = bearer(sign_in(client, user)["access_token"])
        self.rent = self.post("categories", name="Housing/Rent", kind="expense")
        self.food = self.post("categories", name="Groceries", kind="expense")
        self.snacks = self.post("categories", name="Snacks", kind="expense", parent_id=self.food)

    def post(self, path: str, **body: Any) -> str:
        response = self.client.post(f"{API}/{path}", headers=self.headers, json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def spend(self, amount: str, on: str, category: str, merchant: str | None = None) -> None:
        self.post(
            "transactions",
            type="expense",
            amount=amount,
            occurred_on=on,
            category_id=category,
            merchant=merchant,
        )

    def earn(self, amount: str, on: str) -> None:
        self.post("transactions", type="income", amount=amount, occurred_on=on)

    def get(self, path: str, **params: Any) -> dict[str, Any]:
        response = self.client.get(f"{API}/{path}", headers=self.headers, params=params)
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result


@pytest.fixture
def person_factory(client: TestClient, user_factory: Callable[..., User]) -> Callable[[], Person]:
    return lambda: Person(client, user_factory())


@pytest.fixture
def person(person_factory: Callable[[], Person]) -> Person:
    return person_factory()


def november(person: Person) -> None:
    """The month from API_DOCUMENTATION.md §3.10, in miniature."""
    person.earn("85000.00", "2026-11-01")
    person.spend("15000.00", "2026-11-02", person.rent)
    person.spend("4000.00", "2026-11-10", person.food)
    person.spend("870.50", "2026-11-29", person.snacks, merchant="Fresh Mart")
    person.spend("999.00", "2026-12-01", person.food)  # next month


def test_dashboard_totals_and_spending_by_main_category(person: Person) -> None:
    november(person)

    board = person.get("analytics/dashboard", month="2026-11")

    assert (board["month"], board["currency"]) == ("2026-11", "INR")
    assert (board["income_total"], board["expense_total"], board["net"]) == (
        "85000.00",
        "19870.50",
        "65129.50",
    )
    assert board["savings_rate_percent"] == "76.62"
    assert [(c["name"], c["amount"], c["percent"]) for c in board["by_category"]] == [
        ("Housing/Rent", "15000.00", "75.49"),
        ("Groceries", "4870.50", "24.51"),  # includes its sub-category Snacks
    ]


def test_dashboard_budgets_goals_and_recent_transactions(person: Person) -> None:
    november(person)
    person.post("budgets", category_id=person.food, month="2026-11", amount="5000.00")  # 97%
    person.post("budgets", category_id=person.rent, month="2026-11", amount="14000.00")  # over
    person.post("budgets", month="2026-11", amount="40000.00")  # overall, 50%
    fund = person.post("goals", name="Emergency fund", target_amount="100000.00")
    person.client.post(
        f"{API}/goals/{fund}/contributions",
        headers=person.headers,
        json={"amount": "32500.00", "contributed_on": "2026-11-30"},
    )
    paused = person.post("goals", name="Paused goal", target_amount="10.00")
    person.client.patch(f"{API}/goals/{paused}", headers=person.headers, json={"status": "paused"})

    board = person.get("analytics/dashboard", month="2026-11")

    assert board["budgets"] == {"on_track": 1, "warning": 1, "exceeded": 1}
    assert [(g["name"], g["percent"]) for g in board["goals"]] == [("Emergency fund", "32.50")]
    recent = board["recent_transactions"]
    assert len(recent) == 5
    assert recent[0]["occurred_on"] == "2026-12-01"  # latest first, any month
    assert recent[1]["merchant"] == "Fresh Mart"
    assert recent[1]["category_name"] == "Snacks"
    # Savings contributions are not spending (D-17).
    assert board["expense_total"] == "19870.50"


def test_a_month_without_income_has_no_savings_rate(person: Person) -> None:
    person.spend("100.00", "2026-10-05", person.food)

    board = person.get("analytics/dashboard", month="2026-10")

    assert board["savings_rate_percent"] is None
    assert board["net"] == "-100.00"


def test_an_empty_month(person: Person) -> None:
    board = person.get("analytics/dashboard", month="2026-01")

    assert (board["income_total"], board["expense_total"], board["by_category"]) == (
        "0.00",
        "0.00",
        [],
    )
    assert board["budgets"] == {"on_track": 0, "warning": 0, "exceeded": 0}


def test_spending_by_category_over_a_date_range(person: Person) -> None:
    november(person)

    result = person.get(
        "analytics/spending-by-category", **{"from": "2026-11-05", "to": "2026-12-01"}
    )

    assert (result["from"], result["to"], result["total"]) == (
        "2026-11-05",
        "2026-12-01",
        "5869.50",
    )
    assert [(i["name"], i["amount"]) for i in result["items"]] == [("Groceries", "5869.50")]


def test_spending_by_category_defaults_to_this_month(person: Person) -> None:
    today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).date()
    person.spend("42.00", today.isoformat(), person.food)

    result = person.get("analytics/spending-by-category")

    assert result["from"] == today.replace(day=1).isoformat()
    assert result["total"] == "42.00"


def test_trend_has_every_month_oldest_first(person: Person) -> None:
    this_month = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).date().replace(day=1)
    two_ago = add_months(this_month, -2)
    person.earn("1000.00", two_ago.isoformat())
    person.spend("300.00", two_ago.isoformat(), person.food)
    person.spend("50.00", this_month.isoformat(), person.rent)

    months = person.get("analytics/trend", months=3)["months"]

    assert [m["month"] for m in months] == [
        add_months(this_month, offset).strftime("%Y-%m") for offset in (-2, -1, 0)
    ]
    assert [(m["income"], m["expense"], m["net"]) for m in months] == [
        ("1000.00", "300.00", "700.00"),
        ("0.00", "0.00", "0.00"),
        ("0.00", "50.00", "-50.00"),
    ]


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("analytics/dashboard", {"month": "2026-13"}),
        ("analytics/spending-by-category", {"from": "2026-11-30", "to": "2026-11-01"}),
        ("analytics/trend", {"months": 0}),
        ("analytics/trend", {"months": 25}),
    ],
)
def test_invalid_parameters_are_rejected(person: Person, path: str, params: dict[str, Any]) -> None:
    response = person.client.get(f"{API}/{path}", headers=person.headers, params=params)

    assert response.status_code == 422


def test_each_user_sees_only_their_own_figures(person_factory: Callable[[], Person]) -> None:
    asha, ravi = person_factory(), person_factory()
    november(asha)

    board = ravi.get("analytics/dashboard", month="2026-11")
    spending = ravi.get(
        "analytics/spending-by-category", **{"from": "2026-11-01", "to": "2026-11-30"}
    )

    assert (board["income_total"], board["expense_total"]) == ("0.00", "0.00")
    assert board["by_category"] == board["recent_transactions"] == board["goals"] == []
    assert spending["items"] == []
