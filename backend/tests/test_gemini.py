"""The Gemini Developer API adapter (D-10, T-514; M5B step 5).

No test reaches Google: httpx's MockTransport stands in for it and records each request.
The replies follow the generateContent format in Google's API reference.
"""

import contextlib
import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations import llm
from app.integrations.gemini import (
    LOCAL_ID_PREFIX,
    MAX_OUTPUT_TOKENS,
    UNREADABLE_ARGUMENTS,
    GeminiClient,
)
from app.integrations.llm import (
    LlmMessage,
    LlmReply,
    LlmUnavailableError,
    ToolCall,
    ToolResult,
    ToolSpec,
)
from app.models import AiMessage, AiUsage, User
from tests.test_assistant_tools import NOVEMBER, Household
from tests.test_config import make_settings

KEY = "test-key-not-real"
MODEL = "gemini-3.5-flash-lite"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
INSTRUCTIONS = "Answer questions about the user's own money."
CONTEXT = "Today is Sunday 2026-12-13 in the user's time zone (Asia/Kolkata)."
SPEC = ToolSpec(
    "get_spending_summary",
    "Income and spending for a period.",
    {
        "type": "object",
        "properties": {"start_date": {"type": "string", "format": "date"}},
        "additionalProperties": False,
    },
)
QUESTION = LlmMessage("user", "How did November go?")

# The real get_llm_client, kept before the autouse fixture replaces it.
real_get_llm_client = llm.get_llm_client


class FakeGoogle:
    """Answers with the queued responses in order and records every request."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.queue: list[httpx.Response | httpx.HTTPError] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.queue.pop(0)
        if isinstance(item, httpx.HTTPError):
            raise item
        return item

    def body(self, index: int = -1) -> dict[str, Any]:
        return dict(json.loads(self.requests[index].content))


def generated(
    *parts: dict[str, Any],
    finish_reason: str = "STOP",
    prompt_tokens: int = 1500,
    output_tokens: int = 25,
    thoughts: int = 0,
) -> httpx.Response:
    """A generateContent response whose candidate holds `parts`."""
    usage = {
        "promptTokenCount": prompt_tokens,
        "candidatesTokenCount": output_tokens,
        "totalTokenCount": prompt_tokens + output_tokens + thoughts,
    }
    if thoughts:
        usage["thoughtsTokenCount"] = thoughts
    return httpx.Response(
        200,
        json={
            "candidates": [
                {
                    "content": {"role": "model", "parts": list(parts)},
                    "finishReason": finish_reason,
                    "index": 0,
                }
            ],
            "usageMetadata": usage,
            "modelVersion": MODEL,
            "responseId": "response-test-1",
        },
    )


def text(value: str) -> dict[str, Any]:
    return {"text": value}


def function_call(
    name: str, args: Any = None, *, id_: str | None = None, signature: str | None = None
) -> dict[str, Any]:
    call: dict[str, Any] = {"name": name}
    if args is not None:
        call["args"] = args
    if id_ is not None:
        call["id"] = id_
    part: dict[str, Any] = {"functionCall": call}
    if signature is not None:
        part["thoughtSignature"] = signature
    return part


def error(status: int, google_status: str) -> httpx.Response:
    return httpx.Response(
        status,
        json={"error": {"code": status, "message": "Request failed.", "status": google_status}},
    )


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def adapter(google: FakeGoogle) -> GeminiClient:
    return GeminiClient(KEY, MODEL, transport=httpx.MockTransport(google.handle))


def ask(adapter: GeminiClient, *messages: LlmMessage) -> LlmReply:
    return adapter.reply(INSTRUCTIONS, list(messages) or [QUESTION], [SPEC], CONTEXT)


# --- The request -----------------------------------------------------------------------------


def test_a_request_goes_to_generate_content_with_the_key_in_a_header(
    google: FakeGoogle, adapter: GeminiClient
) -> None:
    google.queue.append(generated(text("Hello")))

    ask(adapter)

    (request,) = google.requests
    assert request.method == "POST"
    assert str(request.url) == URL  # the key is never in the URL
    assert request.headers["x-goog-api-key"] == KEY
    assert google.body() == {
        # The fixed instructions first, so Google can cache them; then today's context.
        "systemInstruction": {"parts": [{"text": INSTRUCTIONS}, {"text": CONTEXT}]},
        "contents": [{"role": "user", "parts": [{"text": "How did November go?"}]}],
        "tools": [
            {
                "functionDeclarations": [
                    {
                        "name": SPEC.name,
                        "description": SPEC.description,
                        # Full JSON Schema, additionalProperties included.
                        "parametersJsonSchema": SPEC.parameters,
                    }
                ]
            }
        ],
        # No temperature: Gemini 3.5 ignores it.
        "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS},
    }


def test_tool_calls_and_their_results_go_back_with_their_signatures(
    google: FakeGoogle, adapter: GeminiClient
) -> None:
    google.queue.append(generated(text("Done")))
    calls = (
        ToolCall("call-1", "get_spending_summary", NOVEMBER, signature="c2lnbmF0dXJl"),
        ToolCall(f"{LOCAL_ID_PREFIX}abc", "get_goal_progress", {}),
    )

    ask(
        adapter,
        LlmMessage("user", "What did I spend last month?"),
        LlmMessage("assistant", "In November 2026 you spent ₹2,000.00."),
        QUESTION,
        LlmMessage("assistant", "Let me look.", tool_calls=calls),
        LlmMessage(
            "tool",
            tool_results=(
                ToolResult("call-1", '{"spending": "2000.00"}'),
                ToolResult(f"{LOCAL_ID_PREFIX}abc", '{"error": "No goals."}', is_error=True),
            ),
        ),
    )

    assert google.body()["contents"] == [
        {"role": "user", "parts": [{"text": "What did I spend last month?"}]},
        {"role": "model", "parts": [{"text": "In November 2026 you spent ₹2,000.00."}]},
        {"role": "user", "parts": [{"text": "How did November go?"}]},
        {
            "role": "model",
            "parts": [
                {"text": "Let me look."},
                {
                    "functionCall": {
                        "name": "get_spending_summary",
                        "args": NOVEMBER,
                        "id": "call-1",
                    },
                    "thoughtSignature": "c2lnbmF0dXJl",
                },
                # An ID this adapter made up is not sent back.
                {"functionCall": {"name": "get_goal_progress", "args": {}}},
            ],
        },
        {
            "role": "user",
            "parts": [
                {
                    "functionResponse": {
                        "name": "get_spending_summary",
                        "response": {"spending": "2000.00"},
                        "id": "call-1",
                    }
                },
                {
                    "functionResponse": {
                        "name": "get_goal_progress",
                        "response": {"error": "No goals."},
                    }
                },
            ],
        },
    ]


# --- The reply -------------------------------------------------------------------------------


def test_an_answer_comes_back_with_the_tokens_google_reports(
    google: FakeGoogle, adapter: GeminiClient
) -> None:
    google.queue.append(
        generated(
            text("You spent "), text("₹2,000.00."), prompt_tokens=1800, output_tokens=9, thoughts=40
        )
    )

    # Thinking counts as output.
    assert ask(adapter) == LlmReply("You spent ₹2,000.00.", "end_turn", 1800, 49, model=MODEL)


def test_thought_parts_are_not_shown(google: FakeGoogle, adapter: GeminiClient) -> None:
    google.queue.append(generated({"text": "Thinking about it...", "thought": True}, text("Hi.")))

    assert ask(adapter).text == "Hi."


def test_tool_calls_are_read_with_their_ids_and_signatures(
    google: FakeGoogle, adapter: GeminiClient
) -> None:
    google.queue.append(
        generated(
            function_call("get_spending_summary", NOVEMBER, id_="call-1", signature="c2ln"),
            function_call("get_goal_progress"),  # no arguments, no ID
        )
    )

    reply = ask(adapter)

    assert (reply.text, reply.stop_reason) == ("", "tool_use")
    first, second = reply.tool_calls
    assert first == ToolCall("call-1", "get_spending_summary", NOVEMBER, signature="c2ln")
    assert (second.name, second.arguments, second.signature) == ("get_goal_progress", {}, None)
    assert second.id.startswith(LOCAL_ID_PREFIX)


@pytest.mark.parametrize("args", ["November", [1, 2], 7])
def test_arguments_that_are_not_an_object_are_marked_for_the_tool_to_turn_down(
    google: FakeGoogle, adapter: GeminiClient, args: Any
) -> None:
    google.queue.append(generated(function_call("get_goal_progress", args)))

    (call,) = ask(adapter).tool_calls

    assert call.arguments == {UNREADABLE_ARGUMENTS: True}


@pytest.mark.parametrize(
    ("finish_reason", "stop_reason", "shown"),
    [
        ("STOP", "end_turn", "An answer."),
        ("MAX_TOKENS", "max_tokens", "An answer."),
        ("MALFORMED_FUNCTION_CALL", "end_turn", "An answer."),
        # Google withheld the answer: nothing of it is shown.
        ("SAFETY", "refusal", ""),
        ("RECITATION", "refusal", ""),
        ("PROHIBITED_CONTENT", "refusal", ""),
        ("SPII", "refusal", ""),
        ("BLOCKLIST", "refusal", ""),
    ],
)
def test_why_the_model_stopped(
    google: FakeGoogle,
    adapter: GeminiClient,
    finish_reason: str,
    stop_reason: str,
    shown: str,
) -> None:
    google.queue.append(generated(text("An answer."), finish_reason=finish_reason))

    reply = ask(adapter)

    assert (reply.stop_reason, reply.text, reply.input_tokens) == (stop_reason, shown, 1500)


def test_a_blocked_question_is_declined(google: FakeGoogle, adapter: GeminiClient) -> None:
    google.queue.append(
        httpx.Response(
            200,
            json={
                "promptFeedback": {"blockReason": "SAFETY"},
                "usageMetadata": {"promptTokenCount": 30, "totalTokenCount": 30},
                "modelVersion": MODEL,
            },
        )
    )

    assert ask(adapter) == LlmReply("", "refusal", 30, 0, model=MODEL)


# --- Failures and logs -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "failure",
    [
        error(429, "RESOURCE_EXHAUSTED"),
        error(500, "INTERNAL"),
        error(503, "UNAVAILABLE"),
        error(400, "INVALID_ARGUMENT"),
        error(403, "PERMISSION_DENIED"),
        error(404, "NOT_FOUND"),
        httpx.Response(200, text="<html>not JSON</html>"),
        httpx.Response(200, json={"candidates": []}),
        generated(finish_reason="MISSING_THOUGHT_SIGNATURE"),
        httpx.ReadTimeout("timed out"),
        httpx.ConnectError("connection refused"),
    ],
)
def test_any_failure_means_the_provider_is_unavailable(
    google: FakeGoogle, adapter: GeminiClient, failure: httpx.Response | httpx.HTTPError
) -> None:
    google.queue.append(failure)

    with pytest.raises(LlmUnavailableError):
        ask(adapter)


@pytest.mark.parametrize(
    ("status", "google_status", "level"),
    [
        (429, "RESOURCE_EXHAUSTED", "WARNING"),  # a rate limit: passes
        (503, "UNAVAILABLE", "WARNING"),
        (403, "PERMISSION_DENIED", "ERROR"),  # a wrong key: needs a person
        (404, "NOT_FOUND", "ERROR"),  # a wrong model name
    ],
)
def test_a_failure_is_logged_with_its_status(
    google: FakeGoogle,
    adapter: GeminiClient,
    caplog: pytest.LogCaptureFixture,
    status: int,
    google_status: str,
    level: str,
) -> None:
    google.queue.append(error(status, google_status))

    with caplog.at_level(logging.INFO), pytest.raises(LlmUnavailableError):
        ask(adapter)

    (record,) = [r for r in caplog.records if r.name == "app.integrations.gemini"]
    assert record.levelname == level
    assert vars(record)["status_code"] == status
    assert vars(record)["error_code"] == google_status


def test_logs_never_hold_the_conversation_or_the_key(
    google: FakeGoogle, adapter: GeminiClient, caplog: pytest.LogCaptureFixture
) -> None:
    secrets = ["SECRET-QUESTION", "SECRET-ANSWER", "SECRET-RESULT", "SECRET-ARGUMENT", KEY]
    google.queue += [
        generated(text("SECRET-ANSWER")),
        generated(text("SECRET-ANSWER"), finish_reason="SAFETY"),
        error(500, "INTERNAL"),
        httpx.Response(200, text="SECRET-ANSWER, not JSON"),
    ]
    call = ToolCall("c1", SPEC.name, {"x": "SECRET-ARGUMENT"})
    messages = [
        LlmMessage("user", "SECRET-QUESTION"),
        LlmMessage("assistant", "", tool_calls=(call,)),
        LlmMessage("tool", tool_results=(ToolResult("c1", '"SECRET-RESULT"'),)),
    ]

    with caplog.at_level(logging.DEBUG):
        for _ in range(4):
            with contextlib.suppress(LlmUnavailableError):
                ask(adapter, *messages)

    assert len(google.requests) == 4
    logged = json.dumps([vars(record) for record in caplog.records], default=str)
    for secret in secrets:
        assert secret not in logged


# --- Choosing the client ---------------------------------------------------------------------


def test_the_configured_provider_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(ai_provider="gemini", ai_api_key=KEY, ai_model=MODEL)
    monkeypatch.setattr(llm, "get_settings", lambda: settings)
    llm._gemini_client.cache_clear()
    try:
        client = real_get_llm_client()
        again = real_get_llm_client()
    finally:
        llm._gemini_client.cache_clear()

    assert isinstance(client, GeminiClient)
    assert client.model == MODEL
    assert again is client  # one client, so connections are reused


# --- A whole question, through the API -------------------------------------------------------


@pytest.mark.integration
def test_a_question_with_tool_calls_runs_through_the_api(
    client: TestClient,
    user_factory: Callable[..., User],
    db_session: Session,
    google: FakeGoogle,
    adapter: GeminiClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ravi = Household(client, user_factory(), "Ravi", scale=1)
    monkeypatch.setattr(llm, "get_llm_client", lambda: adapter)
    google.queue += [
        generated(
            function_call("get_spending_summary", NOVEMBER, id_="call-1", signature="c2ln"),
            function_call("get_goal_progress", "not an object"),
            prompt_tokens=1500,
            output_tokens=30,
        ),
        generated(
            text("In November 2026 you spent ₹2,000.00."), prompt_tokens=1700, output_tokens=20
        ),
    ]

    response = ravi.ask()

    assert response.status_code == 201, response.text
    message = response.json()["message"]
    assert message["content"] == "In November 2026 you spent ₹2,000.00."
    assert message["sources"] == [{"tool": "get_spending_summary", "arguments": NOVEMBER}]
    # The second request carries both calls, the signature, and both results.
    model_turn, results = google.body(1)["contents"][-2:]
    assert model_turn["role"] == "model"
    assert model_turn["parts"][0]["thoughtSignature"] == "c2ln"
    assert results["role"] == "user"
    summary, unreadable = (part["functionResponse"] for part in results["parts"])
    assert (summary["name"], summary["id"]) == ("get_spending_summary", "call-1")
    assert summary["response"]["spending"] == "2000.00"
    assert unreadable["name"] == "get_goal_progress"
    assert "not permitted" in unreadable["response"]["error"]
    # Usage is counted from what Google reported, and the answer keeps the model's name.
    usage = db_session.scalars(select(AiUsage)).one()
    assert (usage.input_tokens, usage.output_tokens, usage.model) == (3200, 50, MODEL)
    answer = db_session.scalars(select(AiMessage).where(AiMessage.role == "assistant")).one()
    assert answer.model == MODEL
