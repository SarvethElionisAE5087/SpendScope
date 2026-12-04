"""/api/v1/budgets (T-301, docs/API_DOCUMENTATION.md §3.8, docs/DATABASE.md §4.8)."""

import threading
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.models import Budget, Category, User
from app.repositories import budget_repository
from app.services import budget_service
from tests.auth_support import bearer, sign_in
from tests.factories import make_user

pytestmark = pytest.mark.integration

URL = "/api/v1/budgets"


class Account:
    """A signed-in user with Food (and its sub-category Snacks), Rent and Salary."""

    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])
        self.food = self._post("/api/v1/categories", name="Food", kind="expense")
        self.snacks = self._post(
            "/api/v1/categories", name="Snacks", kind="expense", parent_id=self.food
        )
        self.rent = self._post("/api/v1/categories", name="Rent", kind="expense")
        self.salary = self._post("/api/v1/categories", name="Salary", kind="income")

    def _post(self, url: str, **body: Any) -> str:
        response = self.client.post(url, headers=self.headers, json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def spend(self, amount: str, on: str, category: str) -> None:
        self._post(
            "/api/v1/transactions",
            type="expense",
            amount=amount,
            occurred_on=on,
            category_id=category,
        )

    def create(self, **body: Any) -> Any:
        payload = {"month": "2026-11", "amount": "6000.00", **body}
        return self.client.post(URL, headers=self.headers, json=payload)

    def budget(self, **body: Any) -> dict[str, Any]:
        response = self.create(**body)
        assert response.status_code == 201, response.text
        result: dict[str, Any] = response.json()
        return result

    def month(self, month: str | None = None) -> dict[str, Any]:
        params = {"month": month} if month else {}
        response = self.client.get(URL, headers=self.headers, params=params)
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result


@pytest.fixture
def account(client: TestClient, user_factory: Callable[..., User]) -> Account:
    return Account(client, user_factory())


# --- create and status -------------------------------------------------------------------


def test_a_new_budget_shows_its_limit_and_nothing_spent(account: Account) -> None:
    response = account.create(category_id=account.food)

    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body == {
        "id": body["id"],
        "category": {"id": account.food, "name": "Food", "icon": None, "color": None},
        "month": "2026-11",
        "amount": "6000.00",
        "repeats_monthly": True,
        "alert_thresholds": [80, 100],
        "spent": "0.00",
        "remaining": "6000.00",
        "percent_used": "0.00",
        "status": "ok",
    }


def test_spent_includes_sub_categories_and_only_that_months_expenses(
    account: Account,
) -> None:
    account.spend("3000.00", "2026-11-03", account.food)
    account.spend("1870.50", "2026-11-30", account.snacks)  # rolls up into Food (D-25)
    account.spend("999.00", "2026-12-01", account.food)  # next month
    account.spend("15000.00", "2026-11-01", account.rent)  # another category
    account.budget(category_id=account.food)
    account.budget(amount="40000.00")  # overall

    month = account.month("2026-11")

    [food] = month["items"]
    assert (food["spent"], food["remaining"], food["percent_used"], food["status"]) == (
        "4870.50",
        "1129.50",
        "81.18",
        "warning",  # past the first threshold, 80%
    )
    overall = month["overall"]
    assert overall["category"] is None
    assert (overall["spent"], overall["percent_used"], overall["status"]) == (
        "19870.50",
        "49.68",
        "ok",
    )


def test_an_exceeded_budget_has_negative_remaining(account: Account) -> None:
    account.spend("4870.50", "2026-11-10", account.food)

    body = account.budget(category_id=account.food, amount="4000.00")

    assert (body["remaining"], body["percent_used"], body["status"]) == (
        "-870.50",
        "121.76",
        "exceeded",
    )


def test_custom_thresholds_are_sorted_and_decide_the_warning(account: Account) -> None:
    account.spend("3000.00", "2026-11-10", account.food)

    body = account.budget(category_id=account.food, alert_thresholds=[90, 50])

    assert body["alert_thresholds"] == [50, 90]
    assert body["status"] == "warning"  # 50% used, first threshold 50%


# --- uniqueness (D-19) -------------------------------------------------------------------


@pytest.mark.parametrize("category", ["food", None])
def test_one_budget_per_category_or_overall_per_month(
    account: Account, category: str | None
) -> None:
    body = {"category_id": getattr(account, category)} if category else {}
    account.budget(**body)

    duplicate = account.create(**body, amount="1.00")
    next_month = account.create(**body, month="2026-12")

    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "duplicate_budget"
    assert next_month.status_code == 201


def test_a_deleted_budget_can_be_created_again(account: Account) -> None:
    first = account.budget(category_id=account.food)

    assert account.client.delete(f"{URL}/{first['id']}", headers=account.headers).status_code == 204
    assert account.create(category_id=account.food).status_code == 201


def test_simultaneous_creates_make_exactly_one_budget(
    db_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both requests pass the duplicate check before either inserts; the index decides."""
    with Session(db_engine) as setup:
        user = make_user(setup, email=f"race-{uuid.uuid4().hex[:10]}@example.test")
        category = Category(user_id=user.id, kind="expense", name="Food")
        setup.add(category)
        setup.commit()
        user_id, category_id = user.id, category.id
    barrier = threading.Barrier(2, timeout=10)
    check = budget_repository.live_exists

    def check_then_wait(*args: Any) -> bool:
        found = check(*args)
        barrier.wait()  # both requests have now seen "no budget yet"
        return found

    monkeypatch.setattr(budget_repository, "live_exists", check_then_wait)
    results: list[str] = []

    def attempt() -> None:
        with Session(db_engine) as db:
            try:
                budget_service.create_budget(
                    db,
                    user_id,
                    category_id=category_id,
                    month=date(2026, 12, 1),
                    amount=Decimal("1000"),
                    repeats_monthly=True,
                    alert_thresholds=[80, 100],
                )
                results.append("created")
            except ConflictError as exc:
                results.append(exc.code)

    try:
        threads = [threading.Thread(target=attempt) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        assert sorted(results) == ["created", "duplicate_budget"]
        with Session(db_engine) as db:
            count = db.scalar(
                select(func.count()).select_from(Budget).where(Budget.user_id == user_id)
            )
        assert count == 1
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


# --- validation --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("category", "message"),
    [
        ("salary", "expense categories"),
        ("snacks", "main category"),
    ],
)
def test_budgets_are_for_top_level_expense_categories(
    account: Account, category: str, message: str
) -> None:
    response = account.create(category_id=getattr(account, category))

    assert response.status_code == 422
    assert message in response.json()["errors"][0]["message"]


def test_archived_or_unknown_categories_are_rejected(account: Account) -> None:
    account.client.patch(
        f"/api/v1/categories/{account.rent}", headers=account.headers, json={"is_archived": True}
    )

    archived = account.create(category_id=account.rent)
    unknown = account.create(category_id=str(uuid.uuid4()))

    assert archived.status_code == 422
    assert unknown.status_code == 422
    assert unknown.json()["errors"][0]["field"] == "category_id"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"month": "2026-13"}, "month"),
        ({"month": "2026-1"}, "month"),
        ({"month": "1999-12"}, "month"),
        ({"amount": 6000}, "amount"),
        ({"amount": "0.00"}, "amount"),
        ({"alert_thresholds": []}, "alert_thresholds"),
        ({"alert_thresholds": [0]}, "alert_thresholds.0"),
        ({"alert_thresholds": [101]}, "alert_thresholds.0"),
        ({"alert_thresholds": [80, 80]}, "alert_thresholds"),
        ({"alert_thresholds": [10, 20, 30, 40, 50, 60]}, "alert_thresholds"),
        ({"spent": "0.00"}, "spent"),
    ],
)
def test_invalid_budgets_are_rejected(account: Account, body: dict[str, Any], field: str) -> None:
    response = account.create(**body)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


# --- months and carry-forward (D-18, D-19) -----------------------------------------------


def test_the_list_defaults_to_this_month_in_the_users_time_zone(account: Account) -> None:
    this_month = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m")
    account.budget(category_id=account.food, month=this_month)

    month = account.month()

    assert month["month"] == this_month
    assert [item["category"]["name"] for item in month["items"]] == ["Food"]


def test_a_repeating_budget_carries_into_the_next_month(account: Account) -> None:
    november = account.budget(category_id=account.food)

    december = account.month("2026-12")

    [copy] = december["items"]
    assert copy["id"] != november["id"]
    assert (copy["month"], copy["amount"], copy["repeats_monthly"]) == ("2026-12", "6000.00", True)
    assert len(account.month("2026-12")["items"]) == 1  # read again: still one


def test_changing_a_month_leaves_earlier_months_alone(account: Account) -> None:
    account.budget(category_id=account.food)
    [december] = account.month("2026-12")["items"]

    account.client.patch(
        f"{URL}/{december['id']}", headers=account.headers, json={"amount": "7500.00"}
    )

    assert account.month("2026-11")["items"][0]["amount"] == "6000.00"
    assert account.month("2026-12")["items"][0]["amount"] == "7500.00"
    assert account.month("2027-01")["items"][0]["amount"] == "7500.00"  # latest carries on


def test_a_non_repeating_budget_stays_in_its_month(account: Account) -> None:
    account.budget(category_id=account.food, repeats_monthly=False)

    assert account.month("2026-12")["items"] == []


def test_a_deleted_month_is_not_filled_in_again_and_ends_the_series(account: Account) -> None:
    account.budget(category_id=account.food)
    [december] = account.month("2026-12")["items"]

    account.client.delete(f"{URL}/{december['id']}", headers=account.headers)

    assert account.month("2026-12")["items"] == []
    assert account.month("2027-01")["items"] == []


def test_carry_forward_twice_creates_one_row(account: Account, db_session: Session) -> None:
    account.budget(category_id=account.food)

    budget_repository.carry_forward(db_session, account.user.id, date(2026, 12, 1))
    budget_repository.carry_forward(db_session, account.user.id, date(2026, 12, 1))
    db_session.flush()

    december = db_session.scalar(
        select(func.count())
        .select_from(Budget)
        .where(Budget.user_id == account.user.id, Budget.month == date(2026, 12, 1))
    )
    assert december == 1


# --- read, update, delete ----------------------------------------------------------------


def test_get_update_and_delete(account: Account) -> None:
    created = account.budget(category_id=account.food)
    url = f"{URL}/{created['id']}"

    assert account.client.get(url, headers=account.headers).json() == created
    updated = account.client.patch(
        url,
        headers=account.headers,
        json={"amount": "6500.00", "repeats_monthly": False, "alert_thresholds": [75]},
    ).json()
    assert (updated["amount"], updated["repeats_monthly"], updated["alert_thresholds"]) == (
        "6500.00",
        False,
        [75],
    )
    assert account.client.delete(url, headers=account.headers).status_code == 204
    assert account.client.get(url, headers=account.headers).status_code == 404


@pytest.mark.parametrize(
    "body",
    [{"amount": None}, {"repeats_monthly": None}, {"month": "2026-12"}, {"category_id": None}],
)
def test_invalid_updates_are_rejected(account: Account, body: dict[str, Any]) -> None:
    created = account.budget(category_id=account.food)

    response = account.client.patch(f"{URL}/{created['id']}", headers=account.headers, json=body)

    assert response.status_code == 422


def test_a_category_with_a_budget_cannot_be_deleted(account: Account) -> None:
    account.budget(category_id=account.rent)

    response = account.client.delete(f"/api/v1/categories/{account.rent}", headers=account.headers)

    assert response.status_code == 409
    assert response.json()["code"] == "category_in_use"
    assert "budgets" in response.json()["detail"]


def test_deleting_a_user_deletes_their_budgets(account: Account, db_session: Session) -> None:
    account.budget(category_id=account.food)
    account.budget()

    db_session.delete(account.user)
    db_session.flush()

    assert db_session.scalars(select(Budget)).all() == []
