"""Two-user isolation across the whole API (T-205, docs/DATABASE.md §3, SECURITY.md §4).

Ravi, signed in as himself, uses Asha's IDs everywhere the API accepts an ID: in the path, in
request bodies and in query filters. Every attempt must fail exactly as if the ID did not
exist, and Asha's data must be unchanged afterwards.

The tests are self-checking: `test_every_id_*_is_covered` lists every route and field that
takes an ID straight from the application. A new endpoint, body field or filter that takes
an ID therefore fails the suite until an isolation case is added here.
"""

import re
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.legal import CURRENT_AI_CONSENT_VERSION
from app.main import app
from app.models import User
from tests.auth_support import bearer, sign_in
from tests.image_support import png_bytes
from tests.llm_support import ScriptedLlmClient

pytestmark = pytest.mark.integration

API = "/api/v1"


class Person:
    """A signed-in user with one of everything that can be referenced by ID."""

    def __init__(
        self, client: TestClient, user: User, name: str, llm_client: ScriptedLlmClient
    ) -> None:
        self.client = client
        self.headers = bearer(sign_in(client, user)["access_token"])
        self.category_id = self._create(f"{API}/categories", name=f"{name} food", kind="expense")
        self.sub_category_id = self._create(
            f"{API}/categories", name=f"{name} snacks", kind="expense", parent_id=self.category_id
        )
        self.income_category_id = self._create(
            f"{API}/categories", name=f"{name} bonus", kind="income"
        )
        self.source_id = self._create(f"{API}/income-sources", name=f"{name} job", kind="salary")
        self.transaction_id = self._create(
            f"{API}/transactions",
            type="expense",
            amount="120.00",
            occurred_on="2026-12-01",
            category_id=self.category_id,
            note=f"{name}'s lunch",
        )
        self.income_id = self._create(
            f"{API}/transactions",
            type="income",
            amount="50000.00",
            occurred_on="2026-12-01",
            income_source_id=self.source_id,
        )
        self.budget_id = self._create(
            f"{API}/budgets", category_id=self.category_id, month="2026-12", amount="5000.00"
        )
        self.goal_id = self._create(f"{API}/goals", name=f"{name} fund", target_amount="1000.00")
        response = self.request(
            "POST",
            f"{API}/goals/{self.goal_id}/contributions",
            json={"amount": "100.00", "contributed_on": "2026-11-30"},
        )
        assert response.status_code == 201, response.text
        self.contribution_id = str(response.json()["id"])
        response = self.request("POST", f"{API}/receipts", files={"file": ("r.png", png_bytes())})
        assert response.status_code == 202, response.text
        self.receipt_id = str(response.json()["id"])
        response = self.request(
            "POST",
            f"{API}/assistant/consent",
            json={"enabled": True, "consent_version": CURRENT_AI_CONSENT_VERSION},
        )
        assert response.status_code == 200, response.text
        self.conversation_id = self._create(f"{API}/assistant/conversations")
        # The model drafts an expense, which this user has not saved yet.
        llm_client.call_tools(
            (
                "propose_transaction",
                {
                    "type": "expense",
                    "amount": "75.00",
                    "occurred_on": "2026-12-01",
                    "category": f"{name} food",
                },
            )
        )
        response = self.request(
            "POST",
            f"{API}/assistant/conversations/{self.conversation_id}/messages",
            json={"content": f"{name}'s question"},
        )
        assert response.status_code == 201, response.text
        self.draft_id = str(response.json()["message"]["drafts"][0]["id"])

    def _create(self, url: str, **body: Any) -> str:
        response = self.client.post(url, headers=self.headers, json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        return self.client.request(method, url, headers=self.headers, **kwargs)

    def snapshot(self) -> dict[str, Any]:
        """Everything this user can read, to compare before and after an attack."""
        urls = [
            f"{API}/users/me",
            f"{API}/users/me/profile",
            f"{API}/categories?include_archived=true",
            f"{API}/income-sources",
            f"{API}/transactions",
            f"{API}/budgets?month=2026-12",
            f"{API}/goals",
            f"{API}/goals/{self.goal_id}/contributions",
            f"{API}/analytics/dashboard?month=2026-12",
            f"{API}/reports/monthly/2026-12",
            f"{API}/receipts",
            f"{API}/assistant/consent",
            f"{API}/assistant/usage",
            f"{API}/assistant/conversations",
            f"{API}/assistant/conversations/{self.conversation_id}",
        ]
        return {url: self.request("GET", url).json() for url in urls}


@pytest.fixture
def people(
    client: TestClient, user_factory: Callable[..., User], llm_client: ScriptedLlmClient
) -> tuple[Person, Person]:
    """(asha, ravi): Ravi is the one trying to reach Asha's data."""
    return (
        Person(client, user_factory(), "Asha", llm_client),
        Person(client, user_factory(), "Ravi", llm_client),
    )


def without_request_id(body: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in body.items() if key != "request_id"}


# --- what the application exposes --------------------------------------------------------


def _routes() -> list[tuple[str, str, APIRoute]]:
    return [
        (method, context.path, context.route)
        for context in iter_route_contexts(app.routes)
        if isinstance(context.route, APIRoute) and context.path is not None
        for method in sorted(context.methods or ())
    ]


def routes_with_id_in_path() -> set[tuple[str, str]]:
    """Routes with an ID in the path; other path values (like a month) are not IDs."""
    return {
        (method, path)
        for method, path, route in _routes()
        if any(p.name == "id" or p.name.endswith("_id") for p in route.dependant.path_params)
    }


def id_fields_in_bodies() -> set[tuple[str, str, str]]:
    found = set()
    for method, path, route in _routes():
        model = route.body_field.field_info.annotation if route.body_field else None
        if isinstance(model, type) and issubclass(model, BaseModel):
            found |= {(method, path, name) for name in model.model_fields if name.endswith("_id")}
    return found


def id_fields_in_queries() -> set[tuple[str, str, str]]:
    return {
        (method, path, param.name)
        for method, path, route in _routes()
        for param in route.dependant.query_params
        if param.name.endswith("_id")
    }


# --- 1. Another user's ID in the path ----------------------------------------------------

# Route -> (which of the victim's IDs fills the path, a request body or None).
PATH_CASES: dict[tuple[str, str], tuple[str, dict[str, Any] | None]] = {
    ("PATCH", f"{API}/categories/{{category_id}}"): ("category_id", {"name": "Mine now"}),
    ("DELETE", f"{API}/categories/{{category_id}}"): ("category_id", None),
    ("PATCH", f"{API}/income-sources/{{source_id}}"): ("source_id", {"name": "Mine now"}),
    ("DELETE", f"{API}/income-sources/{{source_id}}"): ("source_id", None),
    ("GET", f"{API}/transactions/{{transaction_id}}"): ("transaction_id", None),
    ("PATCH", f"{API}/transactions/{{transaction_id}}"): ("transaction_id", {"note": "Mine now"}),
    ("DELETE", f"{API}/transactions/{{transaction_id}}"): ("transaction_id", None),
    ("GET", f"{API}/budgets/{{budget_id}}"): ("budget_id", None),
    ("PATCH", f"{API}/budgets/{{budget_id}}"): ("budget_id", {"amount": "1.00"}),
    ("DELETE", f"{API}/budgets/{{budget_id}}"): ("budget_id", None),
    ("GET", f"{API}/goals/{{goal_id}}"): ("goal_id", None),
    ("PATCH", f"{API}/goals/{{goal_id}}"): ("goal_id", {"name": "Mine now"}),
    ("DELETE", f"{API}/goals/{{goal_id}}"): ("goal_id", None),
    ("GET", f"{API}/goals/{{goal_id}}/contributions"): ("goal_id", None),
    ("POST", f"{API}/goals/{{goal_id}}/contributions"): (
        "goal_id",
        {"amount": "-100.00", "contributed_on": "2026-11-30"},
    ),
    ("DELETE", f"{API}/goals/{{goal_id}}/contributions/{{contribution_id}}"): (
        "contribution_id",
        None,
    ),
    ("GET", f"{API}/receipts/{{receipt_id}}"): ("receipt_id", None),
    ("GET", f"{API}/receipts/{{receipt_id}}/image"): ("receipt_id", None),
    ("DELETE", f"{API}/receipts/{{receipt_id}}"): ("receipt_id", None),
    ("POST", f"{API}/receipts/{{receipt_id}}/reprocess"): ("receipt_id", None),
    ("GET", f"{API}/assistant/conversations/{{conversation_id}}"): ("conversation_id", None),
    ("DELETE", f"{API}/assistant/conversations/{{conversation_id}}"): ("conversation_id", None),
    ("POST", f"{API}/assistant/conversations/{{conversation_id}}/messages"): (
        "conversation_id",
        {"content": "What did Asha spend?"},
    ),
    ("POST", f"{API}/receipts/{{receipt_id}}/confirm"): (
        "receipt_id",
        {"type": "income", "amount": "1.00", "occurred_on": "2026-12-01"},
    ),
    ("POST", f"{API}/assistant/messages/{{draft_id}}/confirm"): (
        "draft_id",
        {"type": "income", "amount": "1.00", "occurred_on": "2026-12-01"},
    ),
}


def test_every_id_in_a_path_is_covered() -> None:
    assert routes_with_id_in_path() == set(PATH_CASES)


@pytest.mark.parametrize(("method", "template"), sorted(PATH_CASES))
def test_another_users_id_in_the_path_is_not_found(
    people: tuple[Person, Person], method: str, template: str
) -> None:
    asha, ravi = people
    _, body = PATH_CASES[(method, template)]
    before = asha.snapshot()

    def fill(value_of: Callable[[str], str]) -> str:
        """Each {name} in the path gets the victim's ID of that name (or a random one)."""
        return re.sub(r"{(\w+)}", lambda match: value_of(match.group(1)), template)

    attack = ravi.request(method, fill(lambda name: str(getattr(asha, name))), json=body)
    missing = ravi.request(method, fill(lambda _name: str(uuid.uuid4())), json=body)

    assert attack.status_code == 404
    # Exactly like an ID that does not exist: nothing reveals that Asha's row is real.
    assert without_request_id(attack.json()) == without_request_id(missing.json())
    assert asha.snapshot() == before


# --- 2. Another user's ID inside a request body ------------------------------------------

# (method, route, field) -> (which of the victim's IDs to send, how to build the request).
BodyCase = Callable[[Person, str], tuple[str, dict[str, Any]]]
BODY_CASES: dict[tuple[str, str, str], tuple[str, BodyCase]] = {
    ("POST", f"{API}/categories", "parent_id"): (
        "category_id",
        lambda ravi, ref: (
            f"{API}/categories",
            {"name": "Borrowed", "kind": "expense", "parent_id": ref},
        ),
    ),
    ("POST", f"{API}/transactions", "category_id"): (
        "category_id",
        lambda ravi, ref: (
            f"{API}/transactions",
            {"type": "expense", "amount": "1.00", "occurred_on": "2026-12-01", "category_id": ref},
        ),
    ),
    ("POST", f"{API}/transactions", "income_source_id"): (
        "source_id",
        lambda ravi, ref: (
            f"{API}/transactions",
            {
                "type": "income",
                "amount": "1.00",
                "occurred_on": "2026-12-01",
                "income_source_id": ref,
            },
        ),
    ),
    ("PATCH", f"{API}/transactions/{{transaction_id}}", "category_id"): (
        "category_id",
        lambda ravi, ref: (f"{API}/transactions/{ravi.transaction_id}", {"category_id": ref}),
    ),
    ("POST", f"{API}/budgets", "category_id"): (
        "category_id",
        lambda ravi, ref: (
            f"{API}/budgets",
            {"category_id": ref, "month": "2027-01", "amount": "1.00"},
        ),
    ),
    ("PATCH", f"{API}/transactions/{{transaction_id}}", "income_source_id"): (
        "source_id",
        lambda ravi, ref: (f"{API}/transactions/{ravi.income_id}", {"income_source_id": ref}),
    ),
    # Confirming Ravi's own receipt with Asha's category or income source.
    ("POST", f"{API}/receipts/{{receipt_id}}/confirm", "category_id"): (
        "category_id",
        lambda ravi, ref: (
            f"{API}/receipts/{ravi.receipt_id}/confirm",
            {"type": "expense", "amount": "1.00", "occurred_on": "2026-12-01", "category_id": ref},
        ),
    ),
    ("POST", f"{API}/receipts/{{receipt_id}}/confirm", "income_source_id"): (
        "source_id",
        lambda ravi, ref: (
            f"{API}/receipts/{ravi.receipt_id}/confirm",
            {
                "type": "income",
                "amount": "1.00",
                "occurred_on": "2026-12-01",
                "income_source_id": ref,
            },
        ),
    ),
    # Saving Ravi's own assistant draft with Asha's category or income source.
    ("POST", f"{API}/assistant/messages/{{draft_id}}/confirm", "category_id"): (
        "category_id",
        lambda ravi, ref: (
            f"{API}/assistant/messages/{ravi.draft_id}/confirm",
            {"type": "expense", "amount": "1.00", "occurred_on": "2026-12-01", "category_id": ref},
        ),
    ),
    ("POST", f"{API}/assistant/messages/{{draft_id}}/confirm", "income_source_id"): (
        "source_id",
        lambda ravi, ref: (
            f"{API}/assistant/messages/{ravi.draft_id}/confirm",
            {
                "type": "income",
                "amount": "1.00",
                "occurred_on": "2026-12-01",
                "income_source_id": ref,
            },
        ),
    ),
}


def test_every_id_in_a_request_body_is_covered() -> None:
    assert id_fields_in_bodies() == set(BODY_CASES)


@pytest.mark.parametrize(("method", "route", "field"), sorted(BODY_CASES))
def test_another_users_id_in_a_body_is_rejected_like_an_unknown_one(
    people: tuple[Person, Person], method: str, route: str, field: str
) -> None:
    asha, ravi = people
    attribute, build = BODY_CASES[(method, route, field)]
    asha_before, ravi_before = asha.snapshot(), ravi.snapshot()

    url, body = build(ravi, getattr(asha, attribute))
    attack = ravi.request(method, url, json=body)
    url, body = build(ravi, str(uuid.uuid4()))
    missing = ravi.request(method, url, json=body)

    assert attack.status_code == 422
    assert attack.json()["errors"] == [
        {"field": field, "message": attack.json()["errors"][0]["message"]}
    ]
    assert attack.json()["errors"] == missing.json()["errors"]
    assert asha.snapshot() == asha_before
    assert ravi.snapshot() == ravi_before  # nothing was created or changed


# --- 3. Another user's ID as a query filter ----------------------------------------------

QUERY_CASES: dict[tuple[str, str, str], str] = {
    ("GET", f"{API}/transactions", "category_id"): "category_id",
    ("GET", f"{API}/transactions", "income_source_id"): "source_id",
}


def test_every_id_in_a_query_is_covered() -> None:
    assert id_fields_in_queries() == set(QUERY_CASES)


@pytest.mark.parametrize(("method", "route", "field"), sorted(QUERY_CASES))
def test_filtering_by_another_users_id_finds_nothing(
    people: tuple[Person, Person], method: str, route: str, field: str
) -> None:
    asha, ravi = people
    attribute = QUERY_CASES[(method, route, field)]

    attack = ravi.request(method, route, params={field: getattr(asha, attribute)})
    missing = ravi.request(method, route, params={field: str(uuid.uuid4())})

    assert attack.status_code == 200
    assert attack.json() == missing.json()
    assert attack.json()["items"] == []
    assert attack.json()["totals"] == {"income": "0.00", "expense": "0.00"}


# --- 4. Lists and the signed-in account ----------------------------------------------------


def test_lists_show_only_the_users_own_data(people: tuple[Person, Person]) -> None:
    asha, ravi = people
    asha_ids = {
        asha.category_id,
        asha.sub_category_id,
        asha.income_category_id,
        asha.source_id,
        asha.transaction_id,
        asha.income_id,
        asha.receipt_id,
        asha.conversation_id,
    }

    seen = set()
    for url in (
        f"{API}/categories?include_archived=true",
        f"{API}/income-sources",
        f"{API}/transactions",
        f"{API}/receipts",
        f"{API}/assistant/conversations",
    ):
        seen |= {item["id"] for item in ravi.request("GET", url).json()["items"]}

    assert seen.isdisjoint(asha_ids)
    assert len(seen) == 8  # Ravi's own eight rows
    assert (
        ravi.request("GET", f"{API}/users/me").json()["display_name"]
        != asha.snapshot()[f"{API}/users/me"]["display_name"]
    )


def test_changing_your_own_account_leaves_others_untouched(
    people: tuple[Person, Person],
) -> None:
    asha, ravi = people
    before = asha.snapshot()

    ravi.request("PATCH", f"{API}/users/me", json={"display_name": "Ravi K"})
    ravi.request("PATCH", f"{API}/users/me/profile", json={"base_currency": "USD"})
    ravi.request("POST", f"{API}/users/me/onboarding/complete")
    ravi.request("POST", f"{API}/auth/logout-all")

    assert asha.snapshot() == before
