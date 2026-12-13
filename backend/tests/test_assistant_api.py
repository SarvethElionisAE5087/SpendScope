"""The AI assistant's consent, conversations and limits (M5B step 1; D-26 to D-29,
docs/API_DOCUMENTATION.md §3.13, docs/SECURITY.md §10).

The model is the scripted stand-in from tests/llm_support.py: no test reaches a provider.
"""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.legal import CURRENT_AI_CONSENT_VERSION
from app.models import AiConversation, AiMessage, AiUsage, User, UserFinancialProfile
from app.repositories import export_repository
from app.services import assistant_service
from tests.auth_support import bearer, sign_in
from tests.llm_support import DEFAULT_ANSWER, ScriptedLlmClient

pytestmark = pytest.mark.integration

API = "/api/v1"
ASSISTANT = f"{API}/assistant"


class Chatter:
    """A signed-in user of the assistant."""

    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        return self.client.request(method, url, headers=self.headers, **kwargs)

    def consent(self, enabled: bool, version: str | None = CURRENT_AI_CONSENT_VERSION) -> Any:
        body = {"enabled": enabled, "consent_version": version} if enabled else {"enabled": False}
        return self.request("POST", f"{ASSISTANT}/consent", json=body)

    def turn_on(self) -> None:
        assert self.consent(True).status_code == 200

    def start(self) -> str:
        response = self.request("POST", f"{ASSISTANT}/conversations")
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def ask(self, conversation_id: str, content: str = "How much did I spend on food?") -> Any:
        return self.request(
            "POST",
            f"{ASSISTANT}/conversations/{conversation_id}/messages",
            json={"content": content},
        )

    def conversation(self, conversation_id: str) -> Any:
        return self.request("GET", f"{ASSISTANT}/conversations/{conversation_id}")


@pytest.fixture
def chatter_factory(client: TestClient, user_factory: Callable[..., User]) -> Callable[[], Chatter]:
    return lambda: Chatter(client, user_factory())


@pytest.fixture
def chatter(chatter_factory: Callable[[], Chatter]) -> Chatter:
    """Signed in, with the assistant turned on."""
    person = chatter_factory()
    person.turn_on()
    return person


def count(db: Session, model: type[Any], user_id: uuid.UUID) -> int:
    return int(
        db.scalar(select(func.count()).select_from(model).where(model.user_id == user_id)) or 0
    )


# --- Consent ---------------------------------------------------------------------------------


def test_the_assistant_is_off_until_the_user_turns_it_on(
    chatter_factory: Callable[[], Chatter],
) -> None:
    person = chatter_factory()

    state = person.request("GET", f"{ASSISTANT}/consent").json()
    started = person.request("POST", f"{ASSISTANT}/conversations")

    assert state == {
        "enabled": False,
        "consent_version": None,
        "consented_at": None,
        "current_version": CURRENT_AI_CONSENT_VERSION,
    }
    assert started.status_code == 403
    assert started.json()["code"] == "ai_not_enabled"
    assert person.request("GET", f"{API}/users/me/profile").json()["ai_assistant_enabled"] is False


@pytest.mark.parametrize("version", [None, "2025-01", ""])
def test_turning_on_needs_the_current_consent_version(
    chatter_factory: Callable[[], Chatter], version: str | None
) -> None:
    person = chatter_factory()

    response = person.consent(True, version)

    assert response.status_code == 422
    assert response.json()["code"] == "outdated_consent_version"
    assert response.json()["errors"][0]["field"] == "consent_version"
    assert person.request("GET", f"{ASSISTANT}/consent").json()["enabled"] is False


def test_turning_on_records_which_text_was_accepted_and_when(
    chatter_factory: Callable[[], Chatter],
) -> None:
    person = chatter_factory()
    before = datetime.now(UTC)

    state = person.consent(True).json()

    assert state["enabled"] is True
    assert state["consent_version"] == CURRENT_AI_CONSENT_VERSION
    assert datetime.fromisoformat(state["consented_at"]) >= before - timedelta(seconds=5)
    assert person.request("GET", f"{API}/users/me/profile").json()["ai_assistant_enabled"] is True


def test_the_profile_endpoint_cannot_turn_the_assistant_on(
    chatter_factory: Callable[[], Chatter],
) -> None:
    person = chatter_factory()

    response = person.request(
        "PATCH", f"{API}/users/me/profile", json={"ai_assistant_enabled": True}
    )

    assert response.status_code == 422
    assert person.request("GET", f"{ASSISTANT}/consent").json()["enabled"] is False


def test_consent_to_an_older_text_counts_as_off(chatter: Chatter, db_session: Session) -> None:
    conversation = chatter.start()
    chatter.ask(conversation)
    profile = db_session.get(UserFinancialProfile, chatter.user.id)
    assert profile is not None
    profile.ai_consent_version = "2025-01"
    db_session.flush()

    asked = chatter.ask(conversation)

    assert asked.status_code == 403
    assert asked.json()["code"] == "ai_not_enabled"
    assert chatter.request("GET", f"{ASSISTANT}/consent").json()["enabled"] is False
    assert chatter.request("GET", f"{API}/users/me/profile").json()["ai_assistant_enabled"] is False
    # What was said before stays readable until the user deletes it or turns the assistant off.
    assert len(chatter.conversation(conversation).json()["messages"]) == 2


def test_turning_off_deletes_every_conversation_at_once(
    chatter: Chatter, chatter_factory: Callable[[], Chatter], db_session: Session
) -> None:
    other = chatter_factory()
    other.turn_on()
    other.ask(other.start())
    for _ in range(2):
        chatter.ask(chatter.start())

    state = chatter.consent(False).json()

    assert state == {
        "enabled": False,
        "consent_version": None,
        "consented_at": None,
        "current_version": CURRENT_AI_CONSENT_VERSION,
    }
    db_session.expire_all()
    assert count(db_session, AiConversation, chatter.user.id) == 0
    assert count(db_session, AiMessage, chatter.user.id) == 0
    # The day's count stays, so deleting cannot reset the limit (D-29).
    assert count(db_session, AiUsage, chatter.user.id) == 2
    assert chatter.request("GET", f"{ASSISTANT}/conversations").json()["items"] == []
    # Nobody else's conversations are touched.
    assert count(db_session, AiMessage, other.user.id) == 2


# --- Questions and answers -------------------------------------------------------------------


def test_a_question_is_answered_and_both_are_kept(
    chatter: Chatter, llm_client: ScriptedLlmClient
) -> None:
    conversation = chatter.start()

    response = chatter.ask(conversation, "How much did I spend on food last month?")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["question"]["role"] == "user"
    assert body["question"]["content"] == "How much did I spend on food last month?"
    assert body["message"]["role"] == "assistant"
    assert body["message"]["content"] == DEFAULT_ANSWER
    assert body["usage"] == {"questions_today": 1, "daily_limit": 30}
    detail = chatter.conversation(conversation).json()
    assert [m["id"] for m in detail["messages"]] == [body["question"]["id"], body["message"]["id"]]
    assert detail["title"] == "How much did I spend on food last month?"
    instructions, messages = llm_client.calls[0].instructions, llm_client.calls[0].messages
    assert instructions == assistant_service.INSTRUCTIONS
    assert [(m.role, m.content) for m in messages] == [
        ("user", "How much did I spend on food last month?")
    ]


def test_earlier_questions_and_answers_go_to_the_model_in_order(
    chatter: Chatter, llm_client: ScriptedLlmClient
) -> None:
    conversation = chatter.start()
    llm_client.answer("₹6,240.00 in November.")
    chatter.ask(conversation, "Food in November?")

    chatter.ask(conversation, "And in October?")

    messages = llm_client.calls[1].messages
    assert [(m.role, m.content) for m in messages] == [
        ("user", "Food in November?"),
        ("assistant", "₹6,240.00 in November."),
        ("user", "And in October?"),
    ]


def test_only_the_latest_messages_go_to_the_model(
    chatter: Chatter, llm_client: ScriptedLlmClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(assistant_service, "HISTORY_MESSAGES", 3)
    conversation = chatter.start()
    for number in range(3):
        chatter.ask(conversation, f"Question {number}")

    messages = llm_client.calls[-1].messages
    assert [m.content for m in messages] == ["Question 1", DEFAULT_ANSWER, "Question 2"]


def test_a_long_first_question_gives_a_short_title(chatter: Chatter) -> None:
    conversation = chatter.start()

    chatter.ask(conversation, "Why " + "so " * 60 + "much?\nSecond line")
    chatter.ask(conversation, "Another question")

    title = chatter.conversation(conversation).json()["title"]
    assert len(title) <= assistant_service.TITLE_LENGTH
    assert title.startswith("Why so so")
    assert title.endswith("…")


@pytest.mark.parametrize("content", ["", "   ", "x" * 1001, "bad\x00text"])
def test_questions_are_checked(chatter: Chatter, db_session: Session, content: str) -> None:
    conversation = chatter.start()

    response = chatter.ask(conversation, content)

    assert response.status_code == 422
    assert count(db_session, AiMessage, chatter.user.id) == 0


@pytest.mark.parametrize(
    ("text", "stop_reason", "shown"),
    [
        ("Here is a poem instead.", "refusal", assistant_service.DECLINED_ANSWER),
        ("   ", "end_turn", assistant_service.EMPTY_ANSWER),
    ],
)
def test_a_declined_or_empty_answer_is_replaced(
    chatter: Chatter, llm_client: ScriptedLlmClient, text: str, stop_reason: Any, shown: str
) -> None:
    llm_client.answer(text, stop_reason=stop_reason)

    response = chatter.ask(chatter.start())

    assert response.json()["message"]["content"] == shown


def test_a_provider_failure_keeps_the_question_without_counting_it(
    chatter: Chatter, llm_client: ScriptedLlmClient, db_session: Session
) -> None:
    conversation = chatter.start()
    llm_client.fail()

    response = chatter.ask(conversation, "Still there?")

    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"
    messages = chatter.conversation(conversation).json()["messages"]
    assert [(m["role"], m["content"]) for m in messages] == [("user", "Still there?")]
    assert chatter.request("GET", f"{ASSISTANT}/usage").json()["questions_today"] == 0
    assert count(db_session, AiUsage, chatter.user.id) == 0


def test_tokens_and_cost_are_recorded_from_what_the_provider_reports(
    chatter: Chatter,
    llm_client: ScriptedLlmClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_input_usd_per_mtok", Decimal("0.10"))
    monkeypatch.setattr(settings, "ai_output_usd_per_mtok", Decimal("0.50"))
    llm_client.answer("Done.", input_tokens=1234, output_tokens=56)

    chatter.ask(chatter.start())

    usage = db_session.scalars(select(AiUsage).where(AiUsage.user_id == chatter.user.id)).one()
    # 1234 x 0.10 + 56 x 0.50 = 151.4 US$ millionths, rounded up.
    assert (usage.input_tokens, usage.output_tokens, usage.cost_micro_usd) == (1234, 56, 152)
    assert usage.model == "test-model"


# --- Daily limits (D-29) ---------------------------------------------------------------------


def test_each_user_has_a_daily_question_limit(
    chatter: Chatter, chatter_factory: Callable[[], Chatter], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_daily_question_limit", 2)
    conversation = chatter.start()
    assert chatter.ask(conversation).status_code == 201
    assert chatter.ask(conversation).status_code == 201

    refused = chatter.ask(conversation)

    assert refused.status_code == 429
    assert refused.json()["code"] == "ai_daily_limit_reached"
    assert 0 < int(refused.headers["Retry-After"]) <= 24 * 3600
    assert chatter.request("GET", f"{ASSISTANT}/usage").json() == {
        "questions_today": 2,
        "daily_limit": 2,
    }
    assert len(chatter.conversation(conversation).json()["messages"]) == 4
    # Deleting conversations does not give the questions back.
    chatter.request("DELETE", f"{ASSISTANT}/conversations/{conversation}")
    assert chatter.ask(chatter.start()).status_code == 429
    # Another user still has their own questions.
    other = chatter_factory()
    other.turn_on()
    assert other.ask(other.start()).status_code == 201


def test_questions_from_before_today_do_not_count(
    chatter: Chatter, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_daily_question_limit", 1)
    zone = ZoneInfo("Asia/Kolkata")  # the profile's default time zone
    local_midnight = datetime.combine(datetime.now(zone).date(), time.min, tzinfo=zone)
    db_session.add(
        AiUsage(user_id=chatter.user.id, created_at=local_midnight - timedelta(minutes=1))
    )
    db_session.flush()

    assert chatter.request("GET", f"{ASSISTANT}/usage").json()["questions_today"] == 0
    assert chatter.ask(chatter.start()).status_code == 201


def test_the_server_wide_spending_cap_stops_everyone_for_the_day(
    chatter: Chatter, chatter_factory: Callable[[], Chatter], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    # The default answer costs 100 x 10 + 20 x 10 = 1200 US$ millionths; the cap is 1000.
    monkeypatch.setattr(settings, "ai_input_usd_per_mtok", Decimal(10))
    monkeypatch.setattr(settings, "ai_output_usd_per_mtok", Decimal(10))
    monkeypatch.setattr(settings, "ai_daily_spend_cap_usd", Decimal("0.001"))
    assert chatter.ask(chatter.start()).status_code == 201
    other = chatter_factory()
    other.turn_on()

    refused = other.ask(other.start())

    assert refused.status_code == 503
    assert refused.json()["code"] == "ai_unavailable_today"
    assert 0 < int(refused.headers["Retry-After"]) <= 24 * 3600
    assert other.request("GET", f"{ASSISTANT}/usage").json()["questions_today"] == 0


def test_a_cap_of_zero_turns_the_assistant_off_for_everyone(
    chatter: Chatter, llm_client: ScriptedLlmClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_daily_spend_cap_usd", Decimal(0))

    refused = chatter.ask(chatter.start())

    assert refused.json()["code"] == "ai_unavailable_today"
    assert llm_client.calls == []


# --- Conversations ---------------------------------------------------------------------------


def test_conversations_are_listed_most_recent_first(chatter: Chatter) -> None:
    first, second = chatter.start(), chatter.start()
    chatter.ask(second)
    chatter.ask(first)

    items = chatter.request("GET", f"{ASSISTANT}/conversations").json()["items"]

    assert [item["id"] for item in items] == [first, second]


def test_deleting_a_conversation_removes_its_messages_at_once(
    chatter: Chatter, db_session: Session
) -> None:
    conversation = chatter.start()
    chatter.ask(conversation)

    deleted = chatter.request("DELETE", f"{ASSISTANT}/conversations/{conversation}")

    assert deleted.status_code == 204
    assert chatter.conversation(conversation).status_code == 404
    assert count(db_session, AiMessage, chatter.user.id) == 0


def test_an_unknown_conversation_is_not_found(chatter: Chatter) -> None:
    response = chatter.ask(str(uuid.uuid4()))

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


# --- Retention, export and account deletion --------------------------------------------------


def test_the_purge_erases_idle_conversations_and_old_usage_records(
    chatter: Chatter, db_session: Session
) -> None:
    old, recent = chatter.start(), chatter.start()
    chatter.ask(old)
    chatter.ask(recent)
    now = datetime.now(UTC)
    conversation = db_session.get(AiConversation, uuid.UUID(old))
    assert conversation is not None
    conversation.last_message_at = now - timedelta(days=181)
    db_session.add(AiUsage(user_id=chatter.user.id, created_at=now - timedelta(days=31)))
    db_session.flush()

    removed = assistant_service.purge_expired(db_session, now)

    assert removed == {"ai_conversations": 1, "ai_usage": 1}
    assert chatter.conversation(old).status_code == 404
    assert chatter.conversation(recent).status_code == 200
    assert count(db_session, AiUsage, chatter.user.id) == 2


def test_the_data_export_holds_the_conversations(chatter: Chatter) -> None:
    chatter.ask(chatter.start(), "What did I spend at Fresh Mart?")

    document = chatter.request("POST", f"{API}/users/me/export").json()

    assert len(document["ai_conversations"]) == 1
    assert {m["content"] for m in document["ai_messages"]} == {
        "What did I spend at Fresh Mart?",
        DEFAULT_ANSWER,
    }
    assert len(document["ai_usage"]) == 1


def test_erasing_the_account_erases_its_assistant_data(
    chatter: Chatter, db_session: Session
) -> None:
    chatter.ask(chatter.start())

    export_repository.delete_user(db_session, chatter.user.id)
    db_session.flush()

    for model in (AiConversation, AiMessage, AiUsage):
        assert count(db_session, model, chatter.user.id) == 0
