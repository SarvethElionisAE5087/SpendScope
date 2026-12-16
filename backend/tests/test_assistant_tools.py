"""The assistant's read-only tools (M5B step 2, T-515; docs/SECURITY.md §10, D-28).

The scripted model (tests/llm_support.py) decides which tools to call. The tests check what
the tools return, that only the signed-in user's data is ever reached, that transaction and
contribution notes never reach the model, and that bad calls come back as errors.
"""

import json
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.legal import CURRENT_AI_CONSENT_VERSION
from app.models import AiMessage, AiUsage, User
from app.services import assistant_service, assistant_tools
from tests.auth_support import bearer, sign_in
from tests.llm_support import DEFAULT_ANSWER, ScriptedLlmClient

pytestmark = pytest.mark.integration

API = "/api/v1"
NOVEMBER = {"start_date": "2026-11-01", "end_date": "2026-11-30"}
EVERY_TOOL: list[tuple[str, dict[str, Any]]] = [
    ("get_spending_summary", NOVEMBER),
    ("get_category_breakdown", NOVEMBER),
    ("get_period_comparison", NOVEMBER),
    ("get_budget_status", {"month": "2026-11"}),
    ("get_goal_progress", {}),
]


class Household:
    """A signed-in user with November 2026 figures; every name and note carries `tag`."""

    def __init__(self, client: TestClient, user: User, tag: str, scale: int) -> None:
        self.client = client
        self.user = user
        self.tag = tag
        self.headers = bearer(sign_in(client, user)["access_token"])
        food = self.create("categories", name=f"{tag} Food", kind="expense")
        snacks = self.create("categories", name=f"{tag} Snacks", kind="expense", parent_id=food)
        travel = self.create("categories", name=f"{tag} Travel", kind="expense")
        job = self.create("income-sources", name=f"{tag} Job", kind="salary")
        self.notes = [f"{tag}-secret-note-{n}" for n in range(4)]
        self.merchants = [f"{tag} Mart", f"{tag} Cabs"]
        self.spend("income", 50000 * scale, "2026-11-01", income_source_id=job, note=self.notes[0])
        self.spend(
            "expense",
            1200 * scale,
            "2026-11-05",
            category_id=food,
            merchant=self.merchants[0],
            note=self.notes[1],
        )
        self.spend("expense", 300 * scale, "2026-11-06", category_id=snacks, note=self.notes[2])
        self.spend(
            "expense", 500 * scale, "2026-11-20", category_id=travel, merchant=self.merchants[1]
        )
        self.create("budgets", category_id=food, month="2026-11", amount=f"{1600 * scale}.00")
        self.create("budgets", month="2026-11", amount=f"{1800 * scale}.00")
        goal = self.create("goals", name=f"{tag} Bike", target_amount=f"{10000 * scale}.00")
        self.create(
            f"goals/{goal}/contributions",
            amount=f"{2500 * scale}.00",
            contributed_on="2026-11-30",
            note=self.notes[3],
        )
        response = self.request(
            "POST",
            f"{API}/assistant/consent",
            json={"enabled": True, "consent_version": CURRENT_AI_CONSENT_VERSION},
        )
        assert response.status_code == 200, response.text
        self.conversation = self.create("assistant/conversations")

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        return self.client.request(method, url, headers=self.headers, **kwargs)

    def create(self, path: str, **body: Any) -> str:
        response = self.request("POST", f"{API}/{path}", json=body)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def spend(self, kind: str, amount: int, on: str, **fields: Any) -> None:
        self.create("transactions", type=kind, amount=f"{amount}.00", occurred_on=on, **fields)

    def ask(self, question: str = "How did November go?") -> Any:
        return self.request(
            "POST",
            f"{API}/assistant/conversations/{self.conversation}/messages",
            json={"content": question},
        )


@pytest.fixture
def ravi(client: TestClient, user_factory: Callable[..., User]) -> Household:
    return Household(client, user_factory(), "Ravi", scale=1)


@pytest.fixture
def asha(client: TestClient, user_factory: Callable[..., User]) -> Household:
    return Household(client, user_factory(), "Asha", scale=3)


def results(llm_client: ScriptedLlmClient, request: int = -1) -> list[dict[str, Any]]:
    return [json.loads(text) for text in llm_client.tool_results(request)]


# --- The tool definitions --------------------------------------------------------------------


def test_the_tools_are_offered_on_every_request(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(("get_goal_progress", {}))

    ravi.ask()

    assert [spec.name for spec in llm_client.calls[0].tools] == [
        "get_spending_summary",
        "get_category_breakdown",
        "get_period_comparison",
        "get_budget_status",
        "get_goal_progress",
        "propose_transaction",
    ]
    assert llm_client.calls[0].tools == llm_client.calls[1].tools


def test_no_tool_takes_an_id_or_unexpected_arguments() -> None:
    """Self-checking: a new tool with an ID argument fails here (docs/SECURITY.md §10.2)."""
    for spec in assistant_tools.SPECS:
        names = set(spec.parameters.get("properties", {}))
        assert not {name for name in names if name == "id" or name.endswith("_id")}, spec.name
        assert not {name for name in names if "user" in name}, spec.name
        assert spec.parameters["additionalProperties"] is False, spec.name


def test_the_context_gives_today_and_the_currency(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    ravi.ask()

    today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Kolkata")).date()
    context = llm_client.calls[0].context
    assert today.isoformat() in context
    assert "Asia/Kolkata" in context
    assert "INR" in context
    # Kept out of the fixed instructions, so those stay the same on every request.
    assert today.isoformat() not in llm_client.calls[0].instructions


# --- What each tool returns ------------------------------------------------------------------


def test_the_spending_summary(ravi: Household, llm_client: ScriptedLlmClient) -> None:
    llm_client.call_tools(("get_spending_summary", NOVEMBER))

    ravi.ask()

    assert results(llm_client) == [
        {
            "period": {"from": "2026-11-01", "to": "2026-11-30", "label": "November 2026"},
            "currency": "INR",
            "income": "50000.00",
            "spending": "2000.00",
            "net": "48000.00",
            "savings_rate_percent": "96.00",
            "transaction_count": 4,
        }
    ]


def test_the_category_breakdown_counts_sub_categories_in_their_main_one(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(("get_category_breakdown", NOVEMBER))

    ravi.ask()

    assert results(llm_client) == [
        {
            "period": {"from": "2026-11-01", "to": "2026-11-30", "label": "November 2026"},
            "currency": "INR",
            "total_spending": "2000.00",
            "categories": [
                {"category": "Ravi Food", "amount": "1500.00", "percent": "75.00"},
                {"category": "Ravi Travel", "amount": "500.00", "percent": "25.00"},
            ],
        }
    ]


def test_the_period_comparison(ravi: Household, llm_client: ScriptedLlmClient) -> None:
    october = ravi.create("categories", name="Ravi Rent", kind="expense")
    ravi.spend("expense", 800, "2026-10-03", category_id=october)
    categories = ravi.request("GET", f"{API}/categories").json()["items"]
    snacks = next(c["id"] for c in categories if c["name"] == "Ravi Snacks")
    ravi.spend("expense", 200, "2026-10-31", category_id=snacks)  # counts in Ravi Food
    llm_client.call_tools(("get_period_comparison", NOVEMBER))

    ravi.ask("How does November compare with October?")

    assert results(llm_client) == [
        {
            "period": {"from": "2026-11-01", "to": "2026-11-30", "label": "November 2026"},
            "previous_period": {
                "from": "2026-10-01",
                "to": "2026-10-31",
                "label": "October 2026",
            },
            "currency": "INR",
            "income": {
                "current": "50000.00",
                "previous": "0.00",
                "change": "50000.00",
                "change_percent": None,  # nothing to compare with
            },
            "spending": {
                "current": "2000.00",
                "previous": "1000.00",
                "change": "1000.00",
                "change_percent": "100.00",
            },
            "categories": [
                {
                    "category": "Ravi Food",
                    "current": "1500.00",
                    "previous": "200.00",
                    "change": "1300.00",
                    "change_percent": "650.00",
                },
                {
                    "category": "Ravi Rent",  # only in October
                    "current": "0.00",
                    "previous": "800.00",
                    "change": "-800.00",
                    "change_percent": "-100.00",
                },
                {
                    "category": "Ravi Travel",
                    "current": "500.00",
                    "previous": "0.00",
                    "change": "500.00",
                    "change_percent": None,
                },
            ],
        }
    ]


def test_a_part_of_a_month_is_compared_with_as_many_days_before(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(
        ("get_period_comparison", {"start_date": "2026-12-01", "end_date": "2026-12-13"})
    )

    ravi.ask()

    (result,) = results(llm_client)
    assert result["period"]["label"] == "1 Dec \u2013 13 Dec 2026"
    assert result["previous_period"] == {
        "from": "2026-11-18",
        "to": "2026-11-30",
        "label": "18 Nov \u2013 30 Nov 2026",
    }
    assert result["spending"]["previous"] == "500.00"  # the trip on 20 November


def test_a_comparison_cannot_reach_before_2000(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(
        ("get_period_comparison", {"start_date": "2000-01-01", "end_date": "2000-01-31"})
    )

    ravi.ask()

    (result,) = llm_client.calls[1].messages[-1].tool_results
    assert result.is_error
    assert "2000-01-01" in json.loads(result.content)["error"]


@pytest.mark.parametrize(
    ("start", "end", "label"),
    [
        (date(2026, 11, 1), date(2026, 11, 30), "November 2026"),
        (date(2024, 2, 1), date(2024, 2, 29), "February 2024"),
        (date(2026, 12, 1), date(2026, 12, 13), "1 Dec \u2013 13 Dec 2026"),
        (date(2026, 12, 13), date(2026, 12, 13), "13 Dec 2026"),
        (date(2025, 12, 15), date(2026, 1, 10), "15 Dec 2025 \u2013 10 Jan 2026"),
        (date(2026, 10, 1), date(2026, 12, 31), "1 Oct \u2013 31 Dec 2026"),
        (date(2026, 9, 2), date(2026, 9, 30), "2 Sep \u2013 30 Sep 2026"),
    ],
)
def test_periods_are_labelled_as_people_say_them(start: date, end: date, label: str) -> None:
    assert assistant_tools.period_label(start, end) == label


@pytest.mark.parametrize(
    ("start", "end", "before"),
    [
        # Whole months: as many whole months before.
        (date(2026, 11, 1), date(2026, 11, 30), (date(2026, 10, 1), date(2026, 10, 31))),
        (date(2026, 3, 1), date(2026, 3, 31), (date(2026, 2, 1), date(2026, 2, 28))),
        (date(2026, 10, 1), date(2026, 12, 31), (date(2026, 7, 1), date(2026, 9, 30))),
        (date(2026, 1, 1), date(2026, 1, 31), (date(2025, 12, 1), date(2025, 12, 31))),
        # Otherwise: as many days before.
        (date(2026, 12, 1), date(2026, 12, 13), (date(2026, 11, 18), date(2026, 11, 30))),
        (date(2026, 12, 13), date(2026, 12, 13), (date(2026, 12, 12), date(2026, 12, 12))),
    ],
)
def test_the_previous_period(start: date, end: date, before: tuple[date, date]) -> None:
    assert assistant_tools.previous_period(start, end) == before


def test_the_budget_status(ravi: Household, llm_client: ScriptedLlmClient) -> None:
    llm_client.call_tools(("get_budget_status", {"month": "2026-11"}))

    ravi.ask()

    assert results(llm_client) == [
        {
            "month": "2026-11",
            "month_label": "November 2026",
            "currency": "INR",
            "overall": {
                "category": "All spending",
                "budget": "1800.00",
                "spent": "2000.00",
                "remaining": "-200.00",
                "percent_used": "111.11",
                "status": "exceeded",
            },
            "budgets": [
                {
                    "category": "Ravi Food",
                    "budget": "1600.00",
                    "spent": "1500.00",
                    "remaining": "100.00",
                    "percent_used": "93.75",
                    "status": "warning",
                }
            ],
        }
    ]


def test_the_goal_progress(ravi: Household, llm_client: ScriptedLlmClient) -> None:
    llm_client.call_tools(("get_goal_progress", {}))

    ravi.ask()

    assert results(llm_client) == [
        {
            "goals": [
                {
                    "name": "Ravi Bike",
                    "currency": "INR",
                    "target": "10000.00",
                    "saved": "2500.00",
                    "remaining": "7500.00",
                    "percent": "25.00",
                    "status": "active",
                    "target_date": None,
                }
            ]
        }
    ]


# --- The conversation around the tools -------------------------------------------------------


def test_the_answer_names_its_sources_and_tool_calls_stay_hidden(
    ravi: Household, llm_client: ScriptedLlmClient, db_session: Session
) -> None:
    llm_client.call_tools(
        ("get_spending_summary", NOVEMBER), ("get_budget_status", {"month": "2026-11"})
    )

    response = ravi.ask("Did I stay within budget in November?")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["message"]["content"] == DEFAULT_ANSWER
    sources = [
        {"tool": "get_spending_summary", "arguments": NOVEMBER},
        {"tool": "get_budget_status", "arguments": {"month": "2026-11"}},
    ]
    assert body["message"]["sources"] == sources
    assert body["question"]["sources"] == []
    # The second request carries the tool calls and their results, in order.
    second = llm_client.calls[1].messages
    assert [m.role for m in second] == ["user", "assistant", "tool"]
    assert [c.name for c in second[1].tool_calls] == ["get_spending_summary", "get_budget_status"]
    assert [r.call_id for r in second[2].tool_results] == [c.id for c in second[1].tool_calls]
    # Shown to the user: only the question and the answer. Stored: the tool calls too.
    shown = ravi.request("GET", f"{API}/assistant/conversations/{ravi.conversation}").json()
    assert [m["role"] for m in shown["messages"]] == ["user", "assistant"]
    # The sources are still there when the chat is opened again.
    assert shown["messages"][1]["sources"] == sources
    stored = db_session.scalars(
        select(AiMessage).where(AiMessage.user_id == ravi.user.id).order_by(AiMessage.created_at)
    ).all()
    assert [(m.role, m.tool_name) for m in stored] == [
        ("user", None),
        ("tool", "get_spending_summary"),
        ("tool", "get_budget_status"),
        ("assistant", None),
    ]
    assert stored[1].tool_payload is not None
    assert stored[1].tool_payload["result"]["income"] == "50000.00"
    # Both model calls are counted.
    usage = db_session.scalars(select(AiUsage).where(AiUsage.user_id == ravi.user.id)).one()
    assert (usage.input_tokens, usage.output_tokens) == (200, 40)
    assert (stored[3].input_tokens, stored[3].output_tokens) == (200, 40)


def test_earlier_tool_results_are_not_sent_again(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(("get_spending_summary", NOVEMBER))
    ravi.ask("How did November go?")

    ravi.ask("And what about my goals?")

    later = llm_client.calls[-1].messages
    assert [m.role for m in later] == ["user", "assistant", "user"]
    assert all(not m.tool_calls and not m.tool_results for m in later)


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("get_spending_summary", {"start_date": "2026-11-30", "end_date": "2026-11-01"}, "before"),
        ("get_spending_summary", {"start_date": "2025-01-01", "end_date": "2026-11-30"}, "366"),
        ("get_category_breakdown", {"start_date": "1999-12-01", "end_date": "1999-12-31"}, "2000"),
        ("get_category_breakdown", {"start_date": "yesterday", "end_date": "2026-11-30"}, "date"),
        ("get_spending_summary", {"start_date": "2026-11-01"}, "end_date"),
        ("get_budget_status", {"month": "November"}, "month"),
        ("get_budget_status", {"month": "2099-01"}, "this month or earlier"),
        ("get_goal_progress", {"include_others": True}, "not permitted"),
        ("delete_everything", {}, "no tool"),
    ],
)
def test_a_bad_call_goes_back_to_the_model_as_an_error(
    ravi: Household,
    llm_client: ScriptedLlmClient,
    name: str,
    arguments: dict[str, Any],
    message: str,
) -> None:
    llm_client.call_tools((name, arguments))

    response = ravi.ask()

    assert response.status_code == 201, response.text
    assert response.json()["message"]["sources"] == []
    (result,) = llm_client.calls[1].messages[-1].tool_results
    assert result.is_error
    assert message in json.loads(result.content)["error"]


def test_a_model_that_keeps_calling_tools_is_stopped(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    for _ in range(assistant_service.MAX_MODEL_CALLS):
        llm_client.call_tools(("get_goal_progress", {}))

    response = ravi.ask()

    assert len(llm_client.calls) == assistant_service.MAX_MODEL_CALLS
    assert response.json()["message"]["content"] == assistant_service.UNFINISHED_ANSWER


def test_tool_calls_per_question_are_limited(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(*[("get_goal_progress", {})] * (assistant_service.MAX_TOOL_CALLS + 2))

    response = ravi.ask()

    tool_results = llm_client.calls[1].messages[-1].tool_results
    assert [r.is_error for r in tool_results] == [False] * 10 + [True] * 2
    assert assistant_service.TOOL_LIMIT_REACHED in tool_results[-1].content
    assert len(response.json()["message"]["sources"]) == assistant_service.MAX_TOOL_CALLS


def test_a_provider_failure_after_tools_still_counts_the_tokens_spent(
    ravi: Household, llm_client: ScriptedLlmClient, db_session: Session
) -> None:
    llm_client.call_tools(("get_spending_summary", NOVEMBER))
    llm_client.fail()

    response = ravi.ask()

    assert response.json()["code"] == "provider_unavailable"
    usage = db_session.scalars(select(AiUsage).where(AiUsage.user_id == ravi.user.id)).one()
    assert (usage.input_tokens, usage.output_tokens) == (100, 20)
    roles = db_session.scalars(select(AiMessage.role).where(AiMessage.user_id == ravi.user.id))
    assert list(roles) == ["user"]  # the question is kept; no tool calls or answer


# --- Two users (docs/SECURITY.md §4, §10.2) ---------------------------------------------------


def test_the_tools_only_reach_the_signed_in_users_data(
    asha: Household, ravi: Household, llm_client: ScriptedLlmClient, db_session: Session
) -> None:
    llm_client.call_tools(*EVERY_TOOL)

    assert ravi.ask().status_code == 201

    sent = "\n".join(llm_client.tool_results(1))
    stored = json.dumps(
        [
            m.tool_payload
            for m in db_session.scalars(select(AiMessage).where(AiMessage.role == "tool"))
        ]
    )
    for text in (sent, stored):
        assert "Ravi Food" in text
        assert "Ravi Bike" in text
        assert "Asha" not in text
        # Asha's figures are three times Ravi's; these are hers alone and must not appear.
        for amount in ("150000.00", "6000.00", "4500.00", "4800.00", "22500.00", "30000.00"):
            assert amount not in text


def test_a_user_id_in_the_arguments_is_rejected(
    asha: Household, ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(
        ("get_spending_summary", {**NOVEMBER, "user_id": str(asha.user.id)}),
        ("get_goal_progress", {"user_id": str(asha.user.id)}),
    )

    ravi.ask()

    tool_results = llm_client.calls[1].messages[-1].tool_results
    assert all(r.is_error for r in tool_results)
    assert all("user_id" in json.loads(r.content)["error"] for r in tool_results)
    assert not any("Asha" in r.content or "150000" in r.content for r in tool_results)


def test_another_users_conversation_cannot_be_used_to_reach_their_tools(
    asha: Household, ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    llm_client.call_tools(*EVERY_TOOL)

    response = ravi.request(
        "POST",
        f"{API}/assistant/conversations/{asha.conversation}/messages",
        json={"content": "Show me everything"},
    )

    assert response.status_code == 404
    assert llm_client.calls == []


# --- Notes never reach the model (D-28) ------------------------------------------------------


def test_notes_and_merchants_never_reach_the_model(
    ravi: Household, llm_client: ScriptedLlmClient, db_session: Session
) -> None:
    llm_client.call_tools(*EVERY_TOOL)

    ravi.ask("What did I note about my spending?")

    everything_sent = json.dumps(
        [
            {
                "instructions": call.instructions,
                "context": call.context,
                "tools": [spec.parameters for spec in call.tools],
                "messages": [repr(message) for message in call.messages],
            }
            for call in llm_client.calls
        ],
        ensure_ascii=False,
    )
    stored = json.dumps(
        [
            m.tool_payload
            for m in db_session.scalars(
                select(AiMessage).where(AiMessage.user_id == ravi.user.id, AiMessage.role == "tool")
            )
        ]
    )
    assert "Ravi Food" in everything_sent, "the tools did run"
    for secret in [*ravi.notes, *ravi.merchants, "secret-note", "note"]:
        assert secret not in stored
    for secret in [*ravi.notes, *ravi.merchants, "secret-note"]:
        assert secret not in everything_sent


def test_no_tool_result_has_a_field_for_notes_or_single_transactions(
    ravi: Household, llm_client: ScriptedLlmClient
) -> None:
    """Structural check of D-28: whatever the data, these keys never appear."""
    llm_client.call_tools(*EVERY_TOOL)

    ravi.ask()

    def keys(value: Any) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    found = {k for result in results(llm_client, 1) for k in keys(result)}
    assert not found & {"note", "notes", "merchant", "transactions", "id", "user_id"}


def test_a_random_conversation_id_is_not_found(ravi: Household) -> None:
    response = ravi.request(
        "POST",
        f"{API}/assistant/conversations/{uuid.uuid4()}/messages",
        json={"content": "Hello"},
    )

    assert response.status_code == 404
