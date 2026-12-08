"""CSV export (T-401), personal data export and account deletion (T-402).

docs/API_DOCUMENTATION.md §3.4a and §3.11; docs/SECURITY.md §7 and §8.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Transaction, User
from app.repositories.export_repository import owned_tables
from app.services.account_service import purge_deleted_accounts
from app.services.auth_service import DELETION_GRACE
from app.services.export_service import CSV_COLUMNS
from tests.auth_support import bearer, sign_in
from tests.factories import TEST_PASSWORD

pytestmark = pytest.mark.integration

API = "/api/v1"


class Member:
    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.tokens = sign_in(client, user)
        self.headers = bearer(self.tokens["access_token"])
        self.food = self.post("categories", name="Groceries", kind="expense")
        self.salary = self.post("income-sources", name="Day job", kind="salary")

    def post(self, path: str, **body: Any) -> str:
        response = self.client.post(f"{API}/{path}", headers=self.headers, json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def spend(self, amount: str, on: str, **fields: Any) -> str:
        return self.post(
            "transactions",
            type="expense",
            amount=amount,
            occurred_on=on,
            category_id=self.food,
            **fields,
        )

    def csv(self, **params: str) -> Any:
        return self.client.get(
            f"{API}/transactions/export.csv", headers=self.headers, params=params
        )

    def export(self) -> Any:
        return self.client.post(f"{API}/users/me/export", headers=self.headers)

    def delete_account(self, password: str = TEST_PASSWORD) -> Any:
        return self.client.request(
            "DELETE", f"{API}/users/me", headers=self.headers, json={"password": password}
        )


@pytest.fixture
def member_factory(client: TestClient, user_factory: Callable[..., User]) -> Callable[[], Member]:
    return lambda: Member(client, user_factory())


@pytest.fixture
def member(member_factory: Callable[[], Member]) -> Member:
    return member_factory()


def csv_rows(response: Any) -> list[list[str]]:
    text = response.content.decode("utf-8")
    assert text.startswith("﻿"), "a byte order mark, so Excel reads UTF-8"
    return [line.split(",") for line in text[1:].splitlines()]


# --- CSV export (T-401) ---


def test_csv_lists_the_range_oldest_first_with_names(member: Member) -> None:
    member.spend("450.00", "2026-11-29", merchant="Fresh Mart", note="Weekly", payment_method="upi")
    member.post(
        "transactions",
        type="income",
        amount="85000.00",
        occurred_on="2026-11-01",
        income_source_id=member.salary,
    )
    deleted = member.spend("10.00", "2026-11-15")
    member.client.delete(f"{API}/transactions/{deleted}", headers=member.headers)
    member.spend("99.00", "2026-12-01")  # after the range

    response = member.csv(**{"from": "2026-11-01", "to": "2026-11-30"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"] == (
        'attachment; filename="spendscope-transactions-2026-11-01_2026-11-30.csv"'
    )
    assert csv_rows(response) == [
        CSV_COLUMNS,
        ["2026-11-01", "income", "85000.00", "INR", "", "Day job", "", "", "", "manual"],
        [
            "2026-11-29",
            "expense",
            "450.00",
            "INR",
            "Groceries",
            "",
            "Fresh Mart",
            "Weekly",
            "upi",
            "manual",
        ],
    ]


@pytest.mark.parametrize("text", ["=HYPERLINK(1)", "+91 call", "-5 refund", "@SUM(A1)"])
def test_csv_escapes_text_a_spreadsheet_would_run(member: Member, text: str) -> None:
    member.spend("1.00", "2026-11-02", merchant=text, note=text)

    row = csv_rows(member.csv(**{"from": "2026-11-01", "to": "2026-11-30"}))[1]

    assert row[6] == row[7] == f"'{text}"


def test_csv_defaults_to_this_month_and_checks_the_range(member: Member) -> None:
    today = datetime.now(UTC).date()
    member.spend("5.00", today.isoformat())

    assert len(csv_rows(member.csv())) >= 1
    response = member.csv(**{"from": "2026-11-30", "to": "2026-11-01"})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "from"


def test_csv_holds_only_the_users_own_transactions(member_factory: Callable[[], Member]) -> None:
    asha, ravi = member_factory(), member_factory()
    asha.spend("450.00", "2026-11-29", merchant="Asha's shop")

    rows = csv_rows(ravi.csv(**{"from": "2026-11-01", "to": "2026-11-30"}))

    assert rows == [rows[0]], "only the header"


# --- Personal data export (T-402) ---


def test_export_holds_every_kind_of_owned_data_and_no_secrets(member: Member) -> None:
    member.spend("450.00", "2026-11-29", merchant="Fresh Mart")
    member.post("budgets", month="2026-11", category_id=member.food, amount="5000.00")
    goal = member.post("goals", name="Emergency fund", target_amount="1000.00")
    member.post(f"goals/{goal}/contributions", amount="100.00", contributed_on="2026-11-30")

    response = member.export()

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="spendscope-export-'
    )
    document = response.json()
    assert (document["format"], document["version"]) == ("spendscope-export", 1)
    assert document["account"]["email"] == member.user.email
    # Self-checking: a new table with user data must show up in the export.
    assert {t.name for t in owned_tables()} <= document.keys()
    assert document["transactions"][0]["merchant"] == "Fresh Mart"
    assert document["transactions"][0]["amount"] == "450.00"
    assert document["goal_contributions"][0]["amount"] == "100.00"
    assert len(document["refresh_tokens"]) == 1, "the session, without its token hash"
    text = json.dumps(document)
    for secret in ["password_hash", "token_hash", member.tokens["refresh_token"]]:
        assert secret not in text


def test_export_holds_nothing_of_another_user(member_factory: Callable[[], Member]) -> None:
    asha, ravi = member_factory(), member_factory()
    asha.spend("450.00", "2026-11-29", merchant="Asha's shop")

    text = ravi.export().text

    assert str(asha.user.id) not in text
    assert asha.user.email not in text
    assert "Asha's shop" not in text


# --- Account deletion (T-402) ---


def test_a_wrong_password_deletes_nothing(member: Member) -> None:
    response = member.delete_account("not the password")

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "password"
    assert member.client.get(f"{API}/users/me", headers=member.headers).status_code == 200


def test_deleting_signs_out_everywhere_at_once(member: Member) -> None:
    response = member.delete_account()

    assert response.status_code == 202
    purge_after = datetime.fromisoformat(response.json()["purge_after"])
    assert abs(purge_after - (datetime.now(UTC) + DELETION_GRACE)) < timedelta(minutes=1)
    # The access token stops working at once, and the refresh token is revoked.
    assert member.client.get(f"{API}/users/me", headers=member.headers).status_code == 401
    refresh = member.client.post(
        f"{API}/auth/refresh", json={"refresh_token": member.tokens["refresh_token"]}
    )
    assert refresh.status_code == 401


def test_signing_in_during_the_grace_period_cancels_the_deletion(
    member: Member, db_session: Session
) -> None:
    member.delete_account()

    tokens = sign_in(member.client, member.user)

    assert (
        member.client.get(f"{API}/users/me", headers=bearer(tokens["access_token"])).status_code
        == 200
    )
    db_session.refresh(member.user)
    assert member.user.deletion_requested_at is None


def test_the_purge_removes_the_account_and_its_data_after_30_days(
    member_factory: Callable[[], Member], db_session: Session
) -> None:
    asha, ravi = member_factory(), member_factory()
    asha.spend("450.00", "2026-11-29")
    ravi.spend("120.00", "2026-11-29")
    asha.delete_account()
    asha_id = asha.user.id

    assert purge_deleted_accounts(db_session, datetime.now(UTC) + timedelta(days=29)) == 0
    assert purge_deleted_accounts(db_session, datetime.now(UTC) + timedelta(days=31)) == 1

    db_session.expire_all()
    assert db_session.get(User, asha_id) is None
    owned = select(func.count()).select_from(Transaction)
    assert db_session.scalar(owned.where(Transaction.user_id == asha_id)) == 0
    assert db_session.scalar(owned.where(Transaction.user_id == ravi.user.id)) == 1


def test_wrong_passwords_for_deletion_are_limited(member: Member) -> None:
    for _ in range(5):
        assert member.delete_account("wrong").status_code == 422

    assert member.delete_account().status_code == 429
