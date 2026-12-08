"""/api/v1/analytics (T-303, docs/API_DOCUMENTATION.md §3.10)."""

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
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


# --- GET /reports/monthly/{month} (T-304) ---


def test_monthly_summary_compares_with_the_month_before(person: Person) -> None:
    november(person)
    person.spend("10000.00", "2026-10-05", person.food)
    person.post("budgets", month="2026-11", category_id=person.food, amount="5000.00")
    goal = person.post("goals", name="Emergency fund", target_amount="100000.00")
    for amount, on in [
        ("5000.00", "2026-11-15"),
        ("-1000.00", "2026-11-20"),
        ("300.00", "2026-12-01"),
    ]:
        person.post(f"goals/{goal}/contributions", amount=amount, contributed_on=on)

    summary = person.get("reports/monthly/2026-11")

    assert {
        k: summary[k]
        for k in [
            "month",
            "currency",
            "income_total",
            "expense_total",
            "net",
            "savings_rate_percent",
            "transaction_count",
            "average_daily_expense",
            "previous_month",
            "previous_income_total",
            "previous_expense_total",
            "expense_change_percent",
            "saved_to_goals",
        ]
    } == {
        "month": "2026-11",
        "currency": "INR",
        "income_total": "85000.00",
        "expense_total": "19870.50",
        "net": "65129.50",
        "savings_rate_percent": "76.62",
        "transaction_count": 4,
        "average_daily_expense": "662.35",  # 19870.50 / 30 days
        "previous_month": "2026-10",
        "previous_income_total": "0.00",
        "previous_expense_total": "10000.00",
        "expense_change_percent": "98.71",
        "saved_to_goals": "4000.00",  # 5000 - 1000; the December deposit is not counted
    }
    assert [(c["name"], c["amount"], c["previous_amount"]) for c in summary["by_category"]] == [
        ("Housing/Rent", "15000.00", "0.00"),
        ("Groceries", "4870.50", "10000.00"),  # Snacks rolled up (D-25)
    ]
    assert [(e["amount"], e["category_name"]) for e in summary["largest_expenses"]] == [
        ("15000.00", "Housing/Rent"),
        ("4000.00", "Groceries"),
        ("870.50", "Snacks"),
    ]
    budget = summary["budgets"]["items"][0]
    assert (budget["category"]["name"], budget["spent"], budget["status"]) == (
        "Groceries",
        "4870.50",
        "warning",
    )


def test_an_empty_month_is_all_zero(person: Person) -> None:
    summary = person.get("reports/monthly/2026-06")

    assert summary["expense_total"] == summary["average_daily_expense"] == "0.00"
    assert summary["savings_rate_percent"] is None
    assert summary["expense_change_percent"] is None
    assert summary["transaction_count"] == 0
    assert summary["by_category"] == summary["largest_expenses"] == []


def test_the_current_month_averages_over_the_days_so_far(person: Person) -> None:
    today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).date()
    person.spend("100.00", today.isoformat(), person.food)

    summary = person.get(f"reports/monthly/{today:%Y-%m}")

    expected = (Decimal("100.00") / today.day).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert summary["average_daily_expense"] == str(expected)


@pytest.mark.parametrize("month", ["2026-13", "2026-1", "1999-12", "latest"])
def test_an_invalid_month_is_rejected(person: Person, month: str) -> None:
    response = person.client.get(f"{API}/reports/monthly/{month}", headers=person.headers)

    assert response.status_code == 422


def test_the_summary_only_counts_the_users_own_data(person_factory: Callable[[], Person]) -> None:
    asha, ravi = person_factory(), person_factory()
    november(asha)

    summary = ravi.get("reports/monthly/2026-11")

    assert summary["expense_total"] == "0.00"
    assert summary["transaction_count"] == 0
