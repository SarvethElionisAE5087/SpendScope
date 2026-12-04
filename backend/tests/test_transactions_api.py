"""/api/v1/transactions (T-204, docs/API_DOCUMENTATION.md §3.6, §3.7)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Transaction, User
from app.utils.ids import new_id
from tests.auth_support import bearer, sign_in

pytestmark = pytest.mark.integration

URL = "/api/v1/transactions"
Headers = dict[str, str]


class Account:
    """A signed-in user with categories and an income source made through the API."""

    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])
        self.food = self._post("/api/v1/categories", name="Food", kind="expense")
        self.street_food = self._post(
            "/api/v1/categories", name="Street food", kind="expense", parent_id=self.food
        )
        self.transport = self._post("/api/v1/categories", name="Transport", kind="expense")
        self.bonus = self._post("/api/v1/categories", name="Bonus", kind="income")
        self.job = self._post("/api/v1/income-sources", name="Day job", kind="salary")

    def _post(self, url: str, **body: Any) -> str:
        response = self.client.post(url, headers=self.headers, json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def create(self, headers: Headers | None = None, **body: Any) -> Any:
        payload = {
            "type": "expense",
            "amount": "450.00",
            "occurred_on": "2026-11-29",
            "category_id": self.food,
            **body,
        }
        return self.client.post(URL, headers={**self.headers, **(headers or {})}, json=payload)

    def expense(self, **body: Any) -> dict[str, Any]:
        response = self.create(**body)
        assert response.status_code == 201, response.text
        result: dict[str, Any] = response.json()
        return result

    def page(self, **params: Any) -> dict[str, Any]:
        response = self.client.get(URL, headers=self.headers, params=params)
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result

    def amounts(self, **params: Any) -> list[str]:
        return [item["amount"] for item in self.page(**params)["items"]]


@pytest.fixture
def account_factory(client: TestClient, user_factory: Callable[..., User]) -> Callable[[], Account]:
    return lambda: Account(client, user_factory())


@pytest.fixture
def account(account_factory: Callable[[], Account]) -> Account:
    return account_factory()


# --- create ------------------------------------------------------------------------------


def test_create_returns_the_transaction_with_its_category(account: Account) -> None:
    response = account.create(
        merchant=" Fresh Mart ", note="Weekly groceries", payment_method="upi"
    )

    assert response.status_code == 201
    body = response.json()
    assert response.headers["location"] == f"/api/v1/transactions/{body['id']}"
    assert response.headers["cache-control"] == "no-store"
    assert body["amount"] == "450.00"
    assert body["currency"] == "INR"  # the profile's base currency
    assert body["occurred_on"] == "2026-11-29"
    assert body["category"] == {"id": account.food, "name": "Food", "icon": None, "color": None}
    assert body["income_source"] is None
    assert body["merchant"] == "Fresh Mart"
    assert body["source"] == "manual"
    assert "user_id" not in body


def test_the_currency_follows_the_profile(account: Account) -> None:
    account.client.patch(
        "/api/v1/users/me/profile", headers=account.headers, json={"base_currency": "USD"}
    )

    assert account.expense()["currency"] == "USD"


def test_income_with_a_source_and_an_income_category(account: Account) -> None:
    body = account.expense(
        type="income", amount="45000", category_id=account.bonus, income_source_id=account.job
    )

    assert body["type"] == "income"
    assert body["amount"] == "45000.00"
    assert body["income_source"] == {"id": account.job, "name": "Day job"}
    assert body["category"]["name"] == "Bonus"
    assert account.expense(type="income", category_id=None)["category"] is None


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"amount": 450}, "amount"),  # a JSON number, not a decimal string
        ({"amount": "0.00"}, "amount"),
        ({"amount": "4.505"}, "amount"),
        ({"amount": "1000000000000.00"}, "amount"),
        ({"type": "transfer"}, "type"),
        ({"category_id": None}, "category_id"),  # expenses need a category
        ({"merchant": "x" * 121}, "merchant"),
        ({"note": "x" * 501}, "note"),
        ({"payment_method": "cheque"}, "payment_method"),
        ({"currency": "USD"}, "currency"),  # set by the server
        ({"source": "import"}, "source"),
        ({"user_id": str(new_id())}, "user_id"),
    ],
)
def test_invalid_transactions_are_rejected(
    account: Account, body: dict[str, Any], field: str
) -> None:
    response = account.create(**body)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


def test_the_date_can_be_at_most_a_year_ahead(account: Account) -> None:
    today = datetime.now(UTC).date()

    soon = account.create(occurred_on=(today + timedelta(days=300)).isoformat())
    too_far = account.create(occurred_on=(today + timedelta(days=400)).isoformat())

    assert soon.status_code == 201
    assert too_far.status_code == 422
    assert too_far.json()["errors"][0]["field"] == "occurred_on"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"type": "expense", "category_id": "BONUS"}, "expense category"),
        ({"type": "income", "category_id": "FOOD"}, "income category"),
        ({"type": "expense", "income_source_id": "JOB"}, "Only income"),
    ],
)
def test_categories_and_sources_must_fit_the_type(
    account: Account, body: dict[str, Any], message: str
) -> None:
    ids = {"BONUS": account.bonus, "FOOD": account.food, "JOB": account.job}
    resolved = {key: ids.get(value, value) for key, value in body.items()}

    response = account.create(**resolved)

    assert response.status_code == 422
    assert message in response.json()["errors"][0]["message"]


def test_archived_or_deleted_categories_and_sources_cannot_be_chosen(account: Account) -> None:
    client, headers = account.client, account.headers
    client.patch(
        f"/api/v1/categories/{account.transport}", headers=headers, json={"is_archived": True}
    )
    client.delete(f"/api/v1/income-sources/{account.job}", headers=headers)

    archived = account.create(category_id=account.transport)
    deleted_source = account.create(type="income", category_id=None, income_source_id=account.job)

    assert archived.status_code == 422
    assert archived.json()["errors"][0]["message"] == "This category is archived."
    assert deleted_source.status_code == 422
    assert deleted_source.json()["errors"][0]["field"] == "income_source_id"


def test_another_users_category_or_source_cannot_be_used(
    account_factory: Callable[[], Account],
) -> None:
    asha, ravi = account_factory(), account_factory()

    category = asha.create(category_id=ravi.food)
    source = asha.create(type="income", category_id=None, income_source_id=ravi.job)

    for response in (category, source):
        assert response.status_code == 422
        assert "Choose one of your" in response.json()["errors"][0]["message"]


# --- idempotency -------------------------------------------------------------------------


def test_a_retry_with_the_same_key_returns_the_original(
    account: Account, db_session: Session
) -> None:
    key = {"Idempotency-Key": "5b0f2a8e-2d1c-4f7a-9a51-0c3e6d9b7e21"}

    first = account.create(headers=key)
    retry = account.create(headers=key)

    assert first.status_code == retry.status_code == 201
    assert retry.json() == first.json()
    count = db_session.scalar(select(func.count()).select_from(Transaction))
    assert count == 1


def test_the_same_key_with_a_different_body_is_a_conflict(account: Account) -> None:
    key = {"Idempotency-Key": "key-for-one-transaction"}
    account.create(headers=key)

    response = account.create(headers=key, amount="999.00")

    assert response.status_code == 409
    assert response.json()["code"] == "idempotency_key_reused"


def test_a_key_stays_used_after_its_transaction_is_deleted(account: Account) -> None:
    key = {"Idempotency-Key": "key-for-deleted-one"}
    created = account.create(headers=key).json()
    account.client.delete(f"{URL}/{created['id']}", headers=account.headers)

    assert account.create(headers=key).status_code == 409


def test_keys_are_per_user_and_requests_without_a_key_always_create(
    account_factory: Callable[[], Account],
) -> None:
    asha, ravi = account_factory(), account_factory()
    key = {"Idempotency-Key": "shared-key-value"}

    assert asha.create(headers=key).json()["id"] != ravi.create(headers=key).json()["id"]
    assert asha.expense()["id"] != asha.expense()["id"]


@pytest.mark.parametrize("key", ["short", "x" * 65, "has spaces in it", "semi;colon-key"])
def test_malformed_keys_are_rejected(account: Account, key: str) -> None:
    response = account.create(headers={"Idempotency-Key": key})

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "idempotency-key"


# --- read and list -----------------------------------------------------------------------


def test_get_returns_one_transaction(account: Account) -> None:
    created = account.expense()

    response = account.client.get(f"{URL}/{created['id']}", headers=account.headers)

    assert response.status_code == 200
    assert response.json() == created


def test_list_is_newest_first_with_totals(account: Account) -> None:
    account.expense(amount="10.00", occurred_on="2026-11-01")
    account.expense(amount="30.00", occurred_on="2026-11-03")
    account.expense(amount="20.00", occurred_on="2026-11-02")
    account.expense(amount="25.00", occurred_on="2026-11-02")  # same day: in creation order
    account.expense(type="income", amount="1000.00", category_id=None, occurred_on="2026-11-01")

    page = account.page()

    assert [item["amount"] for item in page["items"]] == [
        "30.00",
        "20.00",
        "25.00",
        "10.00",
        "1000.00",
    ]
    assert page["next_cursor"] is None
    assert page["totals"] == {"income": "1000.00", "expense": "85.00"}


def test_pages_follow_each_other_without_gaps_or_repeats(account: Account) -> None:
    created = [account.expense(occurred_on=f"2026-11-{day:02d}")["id"] for day in (5, 4, 4, 3, 2)]

    seen: list[str] = []
    cursor = None
    while True:
        params: dict[str, Any] = {"limit": 2, **({"cursor": cursor} if cursor else {})}
        page = account.page(**params)
        seen += [item["id"] for item in page["items"]]
        assert page["totals"]["expense"] == "2250.00"  # always the whole result
        cursor = page["next_cursor"]
        if cursor is None:
            break

    assert sorted(seen) == sorted(created)
    assert len(seen) == len(set(seen)) == 5


def test_filters(account: Account) -> None:
    account.expense(amount="100.00", occurred_on="2026-10-31", category_id=account.transport)
    account.expense(amount="200.00", occurred_on="2026-11-10", merchant="Fresh Mart")
    account.expense(
        amount="300.00",
        occurred_on="2026-11-20",
        category_id=account.street_food,
        note="Chaat 50% off",
    )
    account.expense(
        type="income",
        amount="5000.00",
        occurred_on="2026-11-30",
        category_id=None,
        income_source_id=account.job,
    )

    assert account.amounts(**{"from": "2026-11-01", "to": "2026-11-20"}) == ["300.00", "200.00"]
    assert account.amounts(type="income") == ["5000.00"]
    # A parent category includes its sub-categories (D-25).
    assert account.amounts(category_id=account.food) == ["300.00", "200.00"]
    assert account.amounts(category_id=account.street_food) == ["300.00"]
    assert account.amounts(income_source_id=account.job) == ["5000.00"]
    assert account.amounts(q="fresh") == ["200.00"]
    assert account.amounts(q="50%") == ["300.00"]  # % is matched literally
    assert account.amounts(q="%") == ["300.00"]
    assert account.amounts(min_amount="150.00", max_amount="300.00") == ["300.00", "200.00"]
    filtered = account.page(type="expense", **{"from": "2026-11-01"})
    assert filtered["totals"] == {"income": "0.00", "expense": "500.00"}


@pytest.mark.parametrize(
    "params",
    [
        {"from": "2026-11-30", "to": "2026-11-01"},
        {"min_amount": "50.00", "max_amount": "10.00"},
        {"min_amount": "abc"},
        {"limit": 0},
        {"limit": 201},
        {"cursor": "not-a-cursor"},
        {"type": "transfer"},
    ],
)
def test_invalid_list_parameters_are_rejected(account: Account, params: dict[str, Any]) -> None:
    response = account.client.get(URL, headers=account.headers, params=params)

    assert response.status_code == 422


# --- update and delete -------------------------------------------------------------------


def test_update_changes_only_the_fields_sent(account: Account) -> None:
    created = account.expense(merchant="Fresh Mart", note="Weekly")

    response = account.client.patch(
        f"{URL}/{created['id']}",
        headers=account.headers,
        json={"amount": "475.50", "note": None, "category_id": account.street_food},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["amount"] == "475.50"
    assert body["note"] is None
    assert body["merchant"] == "Fresh Mart"
    assert body["category"]["name"] == "Street food"


def test_changing_the_type_must_keep_the_transaction_valid(account: Account) -> None:
    created = account.expense()
    url = f"{URL}/{created['id']}"

    keeps_expense_category = account.client.patch(
        url, headers=account.headers, json={"type": "income"}
    )
    as_income = account.client.patch(
        url,
        headers=account.headers,
        json={"type": "income", "category_id": None, "income_source_id": account.job},
    )
    back_without_category = account.client.patch(
        url, headers=account.headers, json={"type": "expense"}
    )

    assert keeps_expense_category.status_code == 422
    assert as_income.status_code == 200
    assert as_income.json()["income_source"]["name"] == "Day job"
    assert back_without_category.status_code == 422


def test_a_transaction_in_a_since_archived_category_can_still_be_edited(account: Account) -> None:
    created = account.expense(category_id=account.transport)
    account.client.patch(
        f"/api/v1/categories/{account.transport}",
        headers=account.headers,
        json={"is_archived": True},
    )

    response = account.client.patch(
        f"{URL}/{created['id']}", headers=account.headers, json={"note": "Metro card top-up"}
    )

    assert response.status_code == 200
    assert response.json()["category"]["name"] == "Transport"


@pytest.mark.parametrize(
    "body",
    [
        {"amount": None},
        {"type": None},
        {"occurred_on": None},
        {"currency": "USD"},
        {"source": "import"},
    ],
)
def test_invalid_updates_are_rejected(account: Account, body: dict[str, Any]) -> None:
    created = account.expense()

    response = account.client.patch(f"{URL}/{created['id']}", headers=account.headers, json=body)

    assert response.status_code == 422


def test_delete_removes_the_transaction_from_lists_and_totals(account: Account) -> None:
    created = account.expense(category_id=account.transport)
    url = f"{URL}/{created['id']}"

    response = account.client.delete(url, headers=account.headers)

    assert response.status_code == 204
    assert account.client.get(url, headers=account.headers).status_code == 404
    assert account.page()["totals"]["expense"] == "0.00"
    # Its category is no longer in use, so it can be deleted now (D-24).
    category_url = f"/api/v1/categories/{account.transport}"
    assert account.client.delete(category_url, headers=account.headers).status_code == 204


def test_users_cannot_see_or_change_each_others_transactions(
    account_factory: Callable[[], Account],
) -> None:
    asha, ravi = account_factory(), account_factory()
    ashas = asha.expense()
    url = f"{URL}/{ashas['id']}"

    assert ravi.page()["items"] == []
    assert ravi.page()["totals"] == {"income": "0.00", "expense": "0.00"}
    assert ravi.client.get(url, headers=ravi.headers).status_code == 404
    assert ravi.client.patch(url, headers=ravi.headers, json={"note": "x"}).status_code == 404
    assert ravi.client.delete(url, headers=ravi.headers).status_code == 404
    assert asha.client.get(url, headers=asha.headers).status_code == 200
