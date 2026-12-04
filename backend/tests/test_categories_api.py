"""/api/v1/categories (T-201, docs/API_DOCUMENTATION.md §3.5a)."""

import uuid
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any, get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Transaction, User
from app.models.category import CATEGORY_KINDS
from app.schemas.categories import CategoryKind
from app.utils.ids import new_id
from tests.auth_support import REGISTER_URL, bearer, register_payload, sign_in

pytestmark = pytest.mark.integration

URL = "/api/v1/categories"

Headers = dict[str, str]


@pytest.fixture
def headers(client: TestClient, user_factory: Callable[..., User]) -> Headers:
    """A signed-in factory user (no default categories)."""
    return bearer(sign_in(client, user_factory())["access_token"])


def create(client: TestClient, headers: Headers, **body: Any) -> Any:
    payload = {"name": "Pets", "kind": "expense", **body}
    return client.post(URL, headers=headers, json=payload)


def names(client: TestClient, headers: Headers, **params: Any) -> list[str]:
    response = client.get(URL, headers=headers, params=params)
    assert response.status_code == 200
    return [item["name"] for item in response.json()["items"]]


def test_a_new_user_sees_the_default_categories_in_order(client: TestClient) -> None:
    registered = client.post(REGISTER_URL, json=register_payload())
    headers = bearer(registered.json()["tokens"]["access_token"])

    response = client.get(URL, headers=headers)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    items = response.json()["items"]
    assert len(items) == 25
    assert items[0] == {
        "id": items[0]["id"],
        "name": "Food & Dining",
        "kind": "expense",
        "parent_id": None,
        "icon": "restaurant",
        "color": "#F4511E",
        "is_default": True,
        "is_archived": False,
        "sort_order": 0,
    }
    assert "user_id" not in items[0]
    assert names(client, headers, kind="income")[0] == "Salary"
    assert len(names(client, headers, kind="expense")) == 18


def test_create_adds_the_category_last_in_its_kind(client: TestClient, headers: Headers) -> None:
    create(client, headers, name="Rent")

    response = create(client, headers, name="  Pets ", icon="pets", color="#ff9800")

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Pets"
    assert body["color"] == "#FF9800"  # stored in upper case
    assert body["icon"] == "pets"
    assert body["is_default"] is False
    assert body["sort_order"] == 1
    assert names(client, headers) == ["Rent", "Pets"]


@pytest.mark.parametrize("second", ["Pets", "pets", " PETS "])
def test_names_are_unique_per_kind_ignoring_case(
    client: TestClient, headers: Headers, second: str
) -> None:
    create(client, headers, name="Pets")

    response = create(client, headers, name=second)

    assert response.status_code == 409
    assert response.json()["code"] == "duplicate_category"


def test_the_same_name_is_fine_for_the_other_kind(client: TestClient, headers: Headers) -> None:
    create(client, headers, name="Gift", kind="expense")

    assert create(client, headers, name="Gift", kind="income").status_code == 201


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"name": ""}, "name"),
        ({"name": "x" * 61}, "name"),
        ({"name": "Pets\u0000"}, "name"),
        ({"kind": "transfer"}, "kind"),
        ({"color": "orange"}, "color"),
        ({"color": "#FF980"}, "color"),
        ({"icon": "Not An Icon"}, "icon"),
        ({"is_default": True}, "is_default"),  # only the default set is "default"
        ({"user_id": "00000000-0000-7000-8000-000000000000"}, "user_id"),
    ],
)
def test_invalid_categories_are_rejected(
    client: TestClient, headers: Headers, body: dict[str, Any], field: str
) -> None:
    response = create(client, headers, **body)

    assert response.status_code == 422
    assert field in [error["field"] for error in response.json()["errors"]]


def test_a_sub_category_belongs_to_a_top_level_category_of_the_same_kind(
    client: TestClient, headers: Headers
) -> None:
    food = create(client, headers, name="Food").json()
    salary = create(client, headers, name="Salary", kind="income").json()

    child = create(client, headers, name="Street food", parent_id=food["id"])
    wrong_kind = create(client, headers, name="Bonus food", parent_id=salary["id"])
    grandchild = create(client, headers, name="Chaat", parent_id=child.json()["id"])

    assert child.status_code == 201
    assert child.json()["parent_id"] == food["id"]
    assert wrong_kind.status_code == 422
    assert "same kind" in wrong_kind.json()["errors"][0]["message"]
    assert grandchild.status_code == 422
    assert "cannot have sub-categories" in grandchild.json()["errors"][0]["message"]


def test_an_archived_or_unknown_parent_is_rejected(client: TestClient, headers: Headers) -> None:
    food = create(client, headers, name="Food").json()
    client.patch(f"{URL}/{food['id']}", headers=headers, json={"is_archived": True})

    archived_parent = create(client, headers, name="Snacks", parent_id=food["id"])
    unknown_parent = create(client, headers, name="Snacks", parent_id=str(new_id()))

    assert archived_parent.status_code == 422
    assert unknown_parent.status_code == 422
    assert unknown_parent.json()["errors"][0]["field"] == "parent_id"


def test_update_renames_recolours_and_reorders(client: TestClient, headers: Headers) -> None:
    pets = create(client, headers, name="Pets", icon="pets", color="#FF9800").json()

    response = client.patch(
        f"{URL}/{pets['id']}",
        headers=headers,
        json={"name": "Pet care", "color": None, "sort_order": 7},
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["color"], body["icon"], body["sort_order"]) == (
        "Pet care",
        None,  # null clears the colour
        "pets",  # not sent, unchanged
        7,
    )


def test_a_default_category_can_be_renamed(client: TestClient) -> None:
    registered = client.post(REGISTER_URL, json=register_payload())
    headers = bearer(registered.json()["tokens"]["access_token"])
    food = client.get(URL, headers=headers).json()["items"][0]

    response = client.patch(f"{URL}/{food['id']}", headers=headers, json={"name": "Eating out"})

    assert response.status_code == 200
    assert response.json()["name"] == "Eating out"
    assert response.json()["is_default"] is True


def test_renaming_onto_another_category_is_a_conflict(client: TestClient, headers: Headers) -> None:
    create(client, headers, name="Pets")
    rent = create(client, headers, name="Rent").json()

    clash = client.patch(f"{URL}/{rent['id']}", headers=headers, json={"name": "PETS"})
    case_only = client.patch(f"{URL}/{rent['id']}", headers=headers, json={"name": "RENT"})

    assert clash.status_code == 409
    assert clash.json()["code"] == "duplicate_category"
    assert case_only.status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "income"},  # the kind is fixed
        {"parent_id": None},  # so is the parent
        {"name": None},
        {"is_archived": None},
        {"sort_order": -1},
    ],
)
def test_invalid_updates_are_rejected(
    client: TestClient, headers: Headers, body: dict[str, Any]
) -> None:
    pets = create(client, headers).json()

    response = client.patch(f"{URL}/{pets['id']}", headers=headers, json=body)

    assert response.status_code == 422


def test_archived_categories_are_hidden_unless_asked_for(
    client: TestClient, headers: Headers
) -> None:
    pets = create(client, headers, name="Pets").json()
    create(client, headers, name="Rent")

    client.patch(f"{URL}/{pets['id']}", headers=headers, json={"is_archived": True})

    assert names(client, headers) == ["Rent"]
    assert names(client, headers, include_archived="true") == ["Pets", "Rent"]


def test_delete_removes_an_unused_category_and_frees_its_name(
    client: TestClient, headers: Headers, db_session: Session
) -> None:
    pets = create(client, headers, name="Pets").json()

    response = client.delete(f"{URL}/{pets['id']}", headers=headers)

    assert response.status_code == 204
    assert response.headers["cache-control"] == "no-store"
    assert names(client, headers) == []
    assert client.delete(f"{URL}/{pets['id']}", headers=headers).status_code == 404
    assert create(client, headers, name="Pets").status_code == 201
    # Soft delete: the row stays, marked deleted (docs/DATABASE.md §1).
    stored = db_session.scalars(select(Category).where(Category.name == "Pets")).all()
    assert sorted(c.deleted_at is not None for c in stored) == [False, True]


def test_a_category_in_use_cannot_be_deleted(client: TestClient, headers: Headers) -> None:
    food = create(client, headers, name="Food").json()
    create(client, headers, name="Street food", parent_id=food["id"])

    response = client.delete(f"{URL}/{food['id']}", headers=headers)

    assert response.status_code == 409
    assert response.json()["code"] == "category_in_use"
    assert "Archive it instead" in response.json()["detail"]


def test_a_category_with_transactions_cannot_be_deleted(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    headers = bearer(sign_in(client, user)["access_token"])
    food = create(client, headers, name="Food").json()
    db_session.add(
        Transaction(
            user_id=user.id,
            type="expense",
            amount=Decimal("120.00"),
            currency="INR",
            occurred_on=date(2026, 12, 1),
            category_id=uuid.UUID(food["id"]),
        )
    )
    db_session.flush()

    response = client.delete(f"{URL}/{food['id']}", headers=headers)

    assert response.status_code == 409
    assert response.json()["code"] == "category_in_use"
    assert "Archive it instead" in response.json()["detail"]
    archived = client.patch(f"{URL}/{food['id']}", headers=headers, json={"is_archived": True})
    assert archived.status_code == 200  # archiving is the way out (D-24)


def test_users_cannot_see_or_change_each_others_categories(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    asha = bearer(sign_in(client, user_factory())["access_token"])
    ravi = bearer(sign_in(client, user_factory())["access_token"])
    ashas = create(client, asha, name="Pets").json()
    item_url = f"{URL}/{ashas['id']}"

    assert names(client, ravi) == []
    assert client.patch(item_url, headers=ravi, json={"name": "Mine"}).status_code == 404
    assert client.delete(item_url, headers=ravi).status_code == 404
    as_parent = create(client, ravi, name="Snacks", parent_id=ashas["id"])
    assert as_parent.status_code == 422
    # The same name is fine for another user.
    assert create(client, ravi, name="Pets").status_code == 201
    assert names(client, asha) == ["Pets"]


def test_a_malformed_id_is_rejected(client: TestClient, headers: Headers) -> None:
    assert client.patch(f"{URL}/not-a-uuid", headers=headers, json={}).status_code == 422


def test_the_schema_kinds_match_the_database_constraint() -> None:
    assert set(get_args(CategoryKind)) == set(CATEGORY_KINDS)
