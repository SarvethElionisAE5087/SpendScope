"""/api/v1/income-sources (T-202, docs/API_DOCUMENTATION.md §3.5b)."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any, get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import IncomeSource, User
from app.models.income_source import INCOME_FREQUENCIES, INCOME_KINDS
from app.schemas.income_sources import IncomeFrequency, IncomeKind
from tests.auth_support import bearer, sign_in

pytestmark = pytest.mark.integration

URL = "/api/v1/income-sources"

Headers = dict[str, str]


@pytest.fixture
def headers(client: TestClient, user_factory: Callable[..., User]) -> Headers:
    return bearer(sign_in(client, user_factory())["access_token"])


def create(client: TestClient, headers: Headers, **body: Any) -> Any:
    payload = {"name": "Day job", "kind": "salary", **body}
    return client.post(URL, headers=headers, json=payload)


def test_only_a_name_and_kind_are_required(client: TestClient, headers: Headers) -> None:
    response = create(client, headers)

    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "Day job",
        "kind": "salary",
        "expected_amount": None,
        "expected_frequency": None,
        "pay_day": None,
        "is_active": True,
    }


def test_amounts_are_decimal_strings_in_and_out(
    client: TestClient, headers: Headers, db_session: Session
) -> None:
    response = create(
        client,
        headers,
        expected_amount="45000.5",
        expected_frequency="monthly",
        pay_day=28,
    )

    assert response.status_code == 201
    assert response.json()["expected_amount"] == "45000.50"
    stored = db_session.scalars(select(IncomeSource)).one()
    assert stored.expected_amount == Decimal("45000.50")
    listed = client.get(URL, headers=headers).json()["items"]
    assert listed[0]["expected_amount"] == "45000.50"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"expected_amount": 45000.5}, "expected_amount"),  # a JSON number, not a string
        ({"expected_amount": "0"}, "expected_amount"),
        ({"expected_amount": "-10.00"}, "expected_amount"),
        ({"expected_amount": "10.555"}, "expected_amount"),
        ({"expected_amount": "1000000000000.00"}, "expected_amount"),
        ({"expected_amount": "NaN"}, "expected_amount"),
        ({"expected_amount": "lots"}, "expected_amount"),
        ({"pay_day": 0}, "pay_day"),
        ({"pay_day": 32}, "pay_day"),
        ({"kind": "lottery"}, "kind"),
        ({"expected_frequency": "daily"}, "expected_frequency"),
        ({"name": ""}, "name"),
        ({"name": "x" * 101}, "name"),
        ({"name": "Job\u0007"}, "name"),
        ({"is_active": False, "user_id": "00000000-0000-7000-8000-000000000000"}, "user_id"),
    ],
)
def test_invalid_sources_are_rejected(
    client: TestClient, headers: Headers, body: dict[str, Any], field: str
) -> None:
    response = create(client, headers, **body)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


@pytest.mark.parametrize("second", ["Day job", "day JOB", "  Day job  "])
def test_names_are_unique_ignoring_case(client: TestClient, headers: Headers, second: str) -> None:
    create(client, headers)

    response = create(client, headers, name=second)

    assert response.status_code == 409
    assert response.json()["code"] == "duplicate_income_source"


def test_update_changes_only_the_fields_sent(client: TestClient, headers: Headers) -> None:
    source = create(
        client, headers, expected_amount="30000.00", expected_frequency="monthly", pay_day=1
    ).json()

    response = client.patch(
        f"{URL}/{source['id']}",
        headers=headers,
        json={"expected_amount": "32000.00", "pay_day": None, "is_active": False},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["expected_amount"] == "32000.00"
    assert body["pay_day"] is None  # null clears it
    assert body["expected_frequency"] == "monthly"  # not sent, unchanged
    assert body["is_active"] is False


@pytest.mark.parametrize("body", [{"name": None}, {"kind": None}, {"is_active": None}])
def test_required_fields_cannot_be_cleared(
    client: TestClient, headers: Headers, body: dict[str, Any]
) -> None:
    source = create(client, headers).json()

    assert client.patch(f"{URL}/{source['id']}", headers=headers, json=body).status_code == 422


def test_active_sources_are_listed_first(client: TestClient, headers: Headers) -> None:
    old = create(client, headers, name="Old job").json()
    create(client, headers, name="Freelance design", kind="freelance")
    create(client, headers, name="Current job")
    client.patch(f"{URL}/{old['id']}", headers=headers, json={"is_active": False})

    listed = [item["name"] for item in client.get(URL, headers=headers).json()["items"]]

    assert listed == ["Current job", "Freelance design", "Old job"]


def test_delete_hides_the_source_and_frees_its_name(client: TestClient, headers: Headers) -> None:
    source = create(client, headers).json()

    response = client.delete(f"{URL}/{source['id']}", headers=headers)

    assert response.status_code == 204
    assert client.get(URL, headers=headers).json()["items"] == []
    assert client.patch(f"{URL}/{source['id']}", headers=headers, json={}).status_code == 404
    assert create(client, headers).status_code == 201


def test_users_cannot_see_or_change_each_others_sources(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    asha = bearer(sign_in(client, user_factory())["access_token"])
    ravi = bearer(sign_in(client, user_factory())["access_token"])
    ashas = create(client, asha, expected_amount="50000.00").json()
    item_url = f"{URL}/{ashas['id']}"

    assert client.get(URL, headers=ravi).json()["items"] == []
    assert client.patch(item_url, headers=ravi, json={"name": "Mine"}).status_code == 404
    assert client.delete(item_url, headers=ravi).status_code == 404
    assert create(client, ravi).status_code == 201  # same name, different user
    assert client.get(URL, headers=asha).json()["items"][0]["expected_amount"] == "50000.00"


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"kind": "lottery"}, "income_sources_kind_ck"),
        ({"expected_frequency": "daily"}, "income_sources_expected_frequency_ck"),
        ({"expected_amount": Decimal("0")}, "income_sources_expected_amount_ck"),
        ({"pay_day": 32}, "income_sources_pay_day_ck"),
    ],
)
def test_the_database_enforces_the_rules_too(
    db_session: Session,
    user_factory: Callable[..., User],
    values: dict[str, Any],
    constraint: str,
) -> None:
    row: dict[str, Any] = {"name": "Job", "kind": "salary", **values}
    db_session.add(IncomeSource(user_id=user_factory().id, **row))

    with pytest.raises(IntegrityError, match=constraint):
        db_session.flush()


def test_deleting_a_user_deletes_their_sources(
    db_session: Session, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    db_session.add(IncomeSource(user_id=user.id, name="Job", kind="salary"))
    db_session.flush()

    db_session.delete(user)
    db_session.flush()

    assert db_session.scalars(select(IncomeSource)).all() == []


def test_the_schema_choices_match_the_database_constraints() -> None:
    assert set(get_args(IncomeKind)) == set(INCOME_KINDS)
    assert set(get_args(IncomeFrequency)) == set(INCOME_FREQUENCIES)
