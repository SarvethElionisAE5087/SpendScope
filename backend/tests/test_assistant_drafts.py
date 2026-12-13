"""Transactions drafted by the AI assistant (M5B step 4, T-522, F-47; docs/SECURITY.md §10.3).

The model only drafts: `propose_transaction` writes nothing. A transaction exists only after
the user reviews the draft in the app and saves it with POST /assistant/messages/{id}/confirm,
which records `source = 'assistant'`.
"""

import json
import re
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.legal import CURRENT_AI_CONSENT_VERSION
from app.integrations import llm
from app.integrations.llm import FAKE_ANSWER, FakeLlmClient
from app.models import User
from app.services import assistant_tools
from tests.auth_support import bearer, sign_in
from tests.llm_support import ScriptedLlmClient

pytestmark = pytest.mark.integration

API = "/api/v1"
SEP = assistant_tools.CATEGORY_SEPARATOR
UUID_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class Logger:
    """A signed-in user with the assistant on and a few categories (invented names)."""

    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.headers = bearer(sign_in(client, user)["access_token"])
        self.meals = self.create("categories", name="Meals", kind="expense")
        self.kirana = self.create("categories", name="Kirana", kind="expense", parent_id=self.meals)
        self.trips = self.create("categories", name="Trips", kind="expense")
        self.side_gig = self.create("categories", name="Side gig", kind="income")
        hobby = self.create("categories", name="Old hobby", kind="expense")
        archived = self.request("PATCH", f"{API}/categories/{hobby}", json={"is_archived": True})
        assert archived.status_code == 200, archived.text
        response = self.request(
            "POST",
            f"{API}/assistant/consent",
            json={"enabled": True, "consent_version": CURRENT_AI_CONSENT_VERSION},
        )
        assert response.status_code == 200, response.text
        self.conversation = self.create("assistant/conversations")
        zone = self.request("GET", f"{API}/users/me/profile").json()["time_zone"]
        self.today = datetime.now(UTC).astimezone(ZoneInfo(zone)).date()

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        return self.client.request(method, url, headers=self.headers, **kwargs)

    def create(self, path: str, **body: Any) -> str:
        response = self.request("POST", f"{API}/{path}", json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def ask(self, question: str = "Spent 450 on kirana at Fresh Mart") -> Any:
        response = self.request(
            "POST",
            f"{API}/assistant/conversations/{self.conversation}/messages",
            json={"content": question},
        )
        assert response.status_code == 201, response.text
        return response.json()

    def draft_call(self, **changes: Any) -> tuple[str, dict[str, Any]]:
        arguments = {
            "type": "expense",
            "amount": "450.00",
            "occurred_on": self.today.isoformat(),
            "category": "Kirana",
            "merchant": "Fresh Mart",
        }
        arguments.update(changes)
        return ("propose_transaction", {k: v for k, v in arguments.items() if v is not None})

    def confirm(self, draft_id: str, **fields: Any) -> Any:
        body = {
            "type": "expense",
            "amount": "450.00",
            "occurred_on": self.today.isoformat(),
            "category_id": self.kirana,
            "merchant": "Fresh Mart",
            **fields,
        }
        return self.request(
            "POST",
            f"{API}/assistant/messages/{draft_id}/confirm",
            json={k: v for k, v in body.items() if v is not None},
        )

    def drafts(self) -> list[dict[str, Any]]:
        shown = self.request("GET", f"{API}/assistant/conversations/{self.conversation}").json()
        return [draft for message in shown["messages"] for draft in message["drafts"]]

    def transactions(self) -> list[dict[str, Any]]:
        return list(self.request("GET", f"{API}/transactions").json()["items"])


@pytest.fixture
def meera(client: TestClient, user_factory: Callable[..., User]) -> Logger:
    return Logger(client, user_factory())


def model_results(llm_client: ScriptedLlmClient) -> list[dict[str, Any]]:
    return [json.loads(text) for text in llm_client.tool_results()]


def draft_of(meera: Logger, llm_client: ScriptedLlmClient, **changes: Any) -> dict[str, Any]:
    llm_client.call_tools(meera.draft_call(**changes))
    (draft,) = meera.ask()["message"]["drafts"]
    return dict(draft)


# --- Drafting --------------------------------------------------------------------------------


def test_a_draft_is_shown_and_nothing_is_saved(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(meera.draft_call())

    body = meera.ask()

    (draft,) = body["message"]["drafts"]
    assert draft == {
        "id": draft["id"],
        "type": "expense",
        "amount": "450.00",
        "currency": "INR",
        "occurred_on": meera.today.isoformat(),
        "category": {"id": meera.kirana, "name": "Kirana", "icon": None, "color": None},
        "merchant": "Fresh Mart",
        "status": "proposed",
        "transaction_id": None,
    }
    assert body["message"]["sources"] == []  # a draft is not a figure looked up
    assert body["question"]["drafts"] == []
    assert meera.transactions() == []
    # Still there when the chat is opened again.
    assert meera.drafts() == [draft]


def test_the_model_gets_the_draft_without_any_id(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(meera.draft_call())

    meera.ask()

    (result,) = model_results(llm_client)
    assert result["draft"] == {
        "type": "expense",
        "amount": "450.00",
        "currency": "INR",
        "occurred_on": meera.today.isoformat(),
        "category": f"Meals{SEP}Kirana",
        "merchant": "Fresh Mart",
    }
    assert result["saved"] is False
    assert "Nothing is saved" in result["next_step"]
    assert not UUID_PATTERN.search(llm_client.tool_results()[0])


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("kirana", "kirana"),
        ("  KIRANA ", "kirana"),
        (f"Meals{SEP}Kirana", "kirana"),
        ("meals > kirana", "kirana"),
        ("Meals>Kirana", "kirana"),
        ("meals", "meals"),
    ],
)
def test_category_names_match_loosely(
    meera: Logger, llm_client: ScriptedLlmClient, name: str, expected: str
) -> None:
    draft = draft_of(meera, llm_client, category=name)

    assert draft["category"]["id"] == getattr(meera, expected)


def test_an_unknown_category_comes_back_with_the_choices(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(meera.draft_call(category="Petrol"))

    body = meera.ask()

    assert body["message"]["drafts"] == []
    (error,) = model_results(llm_client)
    message = error["error"]
    assert "no expense category with that name" in message
    assert f"Meals{SEP}Kirana" in message
    assert "Trips" in message
    # Only live categories of the same kind, and never the value the model sent.
    assert "Side gig" not in message
    assert "Old hobby" not in message
    assert "Petrol" not in message


def test_categories_of_the_other_kind_do_not_match(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(
        meera.draft_call(type="income", category="Kirana", merchant=None),
        meera.draft_call(type="income", category="side gig", merchant="Acme"),
    )

    body = meera.ask("Got 5000 from my side gig")

    first, second = model_results(llm_client)
    assert "no income category" in first["error"]
    (draft,) = body["message"]["drafts"]
    assert (draft["type"], draft["category"]["id"]) == ("income", meera.side_gig)
    assert second["draft"]["merchant"] == "Acme"


def test_without_a_category_the_user_picks_one_when_saving(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    draft = draft_of(meera, llm_client, category=None, merchant=None)

    assert (draft["category"], draft["merchant"]) == (None, None)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"occurred_on": "tomorrow"}, "today"),
        ({"occurred_on": "1999-12-31"}, "2000-01-01"),
        ({"amount": "0"}, "more than 0"),
        ({"amount": "0.00"}, "more than 0"),
        ({"amount": "12.345"}, "amount"),
        ({"amount": "-5"}, "amount"),
        ({"amount": "1,200"}, "amount"),
        ({"amount": 450}, "amount"),
        ({"type": "transfer"}, "type"),
        ({"merchant": "x" * 121}, "merchant"),
        # A draft can never carry a note (D-28), or reach for an ID.
        ({"note": "for Ravi's birthday"}, "not permitted"),
        ({"user_id": str(uuid.uuid4())}, "not permitted"),
        ({"category_id": str(uuid.uuid4())}, "not permitted"),
    ],
)
def test_a_bad_draft_goes_back_to_the_model(
    meera: Logger,
    llm_client: ScriptedLlmClient,
    changes: dict[str, Any],
    message: str,
) -> None:
    if changes.get("occurred_on") == "tomorrow":
        changes = {"occurred_on": (meera.today + timedelta(days=1)).isoformat()}
    llm_client.call_tools(meera.draft_call(**changes))

    body = meera.ask()

    assert body["message"]["drafts"] == []
    (result,) = llm_client.calls[1].messages[-1].tool_results
    assert result.is_error
    assert message in json.loads(result.content)["error"]


def test_drafts_per_question_are_limited(meera: Logger, llm_client: ScriptedLlmClient) -> None:
    calls = [meera.draft_call(amount=f"{n}.00") for n in range(1, assistant_tools.MAX_DRAFTS + 2)]
    llm_client.call_tools(*calls)

    body = meera.ask("Log these")

    assert [d["amount"] for d in body["message"]["drafts"]] == ["1.00", "2.00", "3.00"]
    assert "At most 3 drafts" in model_results(llm_client)[-1]["error"]


def test_the_tool_and_the_instructions_say_that_nothing_is_saved() -> None:
    spec = assistant_tools.TOOLS["propose_transaction"].spec
    assert "saves nothing" in spec.description
    assert "note" not in spec.parameters["properties"]
    assert spec.parameters["properties"]["amount"]["type"] == "string"


# --- Saving a draft ---------------------------------------------------------------------------


def test_saving_uses_the_fields_the_user_reviewed(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    draft = draft_of(meera, llm_client)
    yesterday = (meera.today - timedelta(days=1)).isoformat()

    # The user changed every field in the form and added a note.
    response = meera.confirm(
        draft["id"],
        amount="475.00",
        occurred_on=yesterday,
        category_id=meera.trips,
        merchant="Corner Shop",
        note="Weekly shop",
    )

    assert response.status_code == 201, response.text
    saved = response.json()
    assert response.headers["Location"] == f"/api/v1/transactions/{saved['id']}"
    assert (saved["source"], saved["amount"], saved["note"]) == (
        "assistant",
        "475.00",
        "Weekly shop",
    )
    assert saved["category"]["id"] == meera.trips
    assert [t["id"] for t in meera.transactions()] == [saved["id"]]
    # The card then shows what was saved, not what the assistant proposed.
    assert meera.drafts() == [
        {
            "id": draft["id"],
            "type": "expense",
            "amount": "475.00",
            "currency": "INR",
            "occurred_on": yesterday,
            "category": {"id": meera.trips, "name": "Trips", "icon": None, "color": None},
            "merchant": "Corner Shop",
            "status": "confirmed",
            "transaction_id": saved["id"],
        }
    ]


def test_a_draft_saved_as_income_shows_as_income(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    draft = draft_of(meera, llm_client)

    saved = meera.confirm(
        draft["id"], type="income", amount="5000.00", category_id=None, merchant=None
    )

    assert saved.status_code == 201, saved.text
    (shown,) = meera.drafts()
    assert (shown["type"], shown["amount"], shown["category"], shown["merchant"]) == (
        "income",
        "5000.00",
        None,
        None,
    )


def test_a_draft_is_saved_only_once(meera: Logger, llm_client: ScriptedLlmClient) -> None:
    draft = draft_of(meera, llm_client)
    assert meera.confirm(draft["id"]).status_code == 201

    again = meera.confirm(draft["id"])

    assert again.status_code == 409
    assert again.json()["code"] == "draft_already_confirmed"
    assert len(meera.transactions()) == 1


def test_saving_checks_the_transaction_like_any_other(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    draft = draft_of(meera, llm_client, category=None)

    refused = meera.confirm(draft["id"], category_id=None)

    assert refused.status_code == 422
    assert refused.json()["errors"][0]["field"] == "category_id"
    assert meera.drafts()[0]["status"] == "proposed"
    assert meera.confirm(draft["id"]).status_code == 201


def test_only_drafts_can_be_saved(meera: Logger, llm_client: ScriptedLlmClient) -> None:
    llm_client.call_tools(("get_goal_progress", {}))
    body = meera.ask("How are my goals?")
    shown = meera.request("GET", f"{API}/assistant/conversations/{meera.conversation}").json()
    question_id, answer_id = (m["id"] for m in shown["messages"])

    for message_id in (question_id, answer_id, str(uuid.uuid4())):
        response = meera.confirm(message_id)
        assert response.status_code == 404, message_id
        assert response.json()["code"] == "not_found"
    assert body["message"]["drafts"] == []
    assert meera.transactions() == []


def test_a_deleted_transaction_leaves_the_draft_saved_without_a_link(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    draft = draft_of(meera, llm_client)
    saved = meera.confirm(draft["id"]).json()

    assert meera.request("DELETE", f"{API}/transactions/{saved['id']}").status_code == 204

    (shown,) = meera.drafts()
    assert (shown["status"], shown["transaction_id"]) == ("confirmed", None)


def test_a_draft_shows_its_category_as_it_is_now(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    draft_of(meera, llm_client)

    renamed = meera.request("PATCH", f"{API}/categories/{meera.kirana}", json={"name": "Grocery"})

    assert renamed.status_code == 200, renamed.text
    assert meera.drafts()[0]["category"]["name"] == "Grocery"


def test_turning_the_assistant_off_deletes_drafts_but_keeps_saved_transactions(
    meera: Logger, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(meera.draft_call(), meera.draft_call(amount="99.00"))
    first, second = meera.ask()["message"]["drafts"]
    saved = meera.confirm(first["id"]).json()

    off = meera.request("POST", f"{API}/assistant/consent", json={"enabled": False})

    assert off.status_code == 200
    assert meera.confirm(second["id"]).status_code == 404
    assert [(t["id"], t["source"]) for t in meera.transactions()] == [(saved["id"], "assistant")]


# --- The development stand-in ---------------------------------------------------------------


def test_the_fake_model_drafts_simple_logging_messages(
    meera: Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(llm, "get_llm_client", lambda: FakeLlmClient("fake-small"))

    logged = meera.ask("Spent 450 on kirana at Fresh Mart")
    retried = meera.ask("Paid 99 for petrol")
    asked = meera.ask("How much did I spend this month?")

    (draft,) = logged["message"]["drafts"]
    assert (draft["amount"], draft["category"]["id"], draft["merchant"]) == (
        "450.00",
        meera.kirana,
        "Fresh Mart",
    )
    assert draft["occurred_on"] == meera.today.isoformat()
    assert logged["message"]["content"].startswith("Here is a draft expense of 450.00 INR")
    # No category called "petrol": the fake drafts again without one.
    (draft,) = retried["message"]["drafts"]
    assert (draft["amount"], draft["category"]) == ("99.00", None)
    assert asked["message"]["content"] == FAKE_ANSWER
    assert asked["message"]["drafts"] == []


def test_the_fake_dates_a_draft_from_the_context_line() -> None:
    client = FakeLlmClient("fake-small")
    tools = [assistant_tools.TOOLS["propose_transaction"].spec]

    reply = client.reply(
        "", [llm.LlmMessage(role="user", content="Spent 10 on tea")], tools, "Today is 2026-01-31"
    )

    (call,) = reply.tool_calls
    assert call.arguments == {
        "type": "expense",
        "amount": "10",
        "occurred_on": "2026-01-31",
        "category": "tea",
    }
    assert date.fromisoformat(call.arguments["occurred_on"]).month == 1
