"""The AI assistant's language model (T-514).

`LlmClient` is the interface the assistant service uses, so a provider can be added or
swapped without touching the service. The clients:

- `GeminiClient` (AI_PROVIDER=gemini, `app/integrations/gemini.py`): the real provider
  (D-10), Google's Gemini Developer API.
- `FakeLlmClient` (AI_PROVIDER=fake, development only) gives the same short answer, except
  that it drafts a transaction for messages such as "Spent 450 on groceries at Fresh Mart",
  so the whole drafting flow can be tried without a provider.
- `DisabledLlmClient` (AI_PROVIDER=none, the default) never answers.

Tests replace `get_llm_client`. An adapter receives only what the service passes in: the
instructions, the conversation's messages, the tool definitions and a short context line.
It must never log message text or tool results (docs/SECURITY.md §10).

The types are provider-neutral. Tool calls come back on an assistant message, and their
results go to the model in a message of role "tool"; each adapter converts these to its
provider's format.
"""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Any, Literal, Protocol

from app.core.config import get_settings

# Why the model stopped: it finished, it hit its length limit, it declined to answer, or
# it asked for tools.
StopReason = Literal["end_turn", "max_tokens", "refusal", "tool_use"]


class LlmUnavailableError(Exception):
    """The provider cannot answer now: switched off, unreachable, timed out or overloaded."""


@dataclass(frozen=True)
class ToolSpec:
    """A tool the model may call. `parameters` is the JSON Schema of its arguments."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    # The provider's ID for the call, echoed back with its result.
    id: str
    name: str
    arguments: dict[str, Any]
    # Opaque data a provider needs back with the call, such as Gemini's thought signature.
    signature: str | None = None


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    # JSON text: the result, or an error the model can act on.
    content: str
    is_error: bool = False


@dataclass(frozen=True)
class LlmMessage:
    role: Literal["user", "assistant", "tool"]
    content: str = ""
    # On an assistant message: the tools it asked for.
    tool_calls: tuple[ToolCall, ...] = ()
    # On a tool message: the results, one per call.
    tool_results: tuple[ToolResult, ...] = ()


@dataclass(frozen=True)
class LlmReply:
    text: str
    stop_reason: StopReason
    # As the provider reports them; the spending cap is counted from these (D-29).
    input_tokens: int
    output_tokens: int
    model: str
    tool_calls: tuple[ToolCall, ...] = ()


class LlmClient(Protocol):
    name: str

    def reply(
        self,
        instructions: str,
        messages: Sequence[LlmMessage],
        tools: Sequence[ToolSpec],
        context: str,
    ) -> LlmReply:
        """The model's next turn: an answer, or tool calls. Raise LlmUnavailableError if the
        provider cannot answer.

        `instructions` and `tools` are the same on every request, so a provider can cache
        them; `context` (today's date, the user's currency) changes and must be sent after
        them.
        """
        ...


class DisabledLlmClient:
    name = "none"

    def reply(
        self,
        instructions: str,
        messages: Sequence[LlmMessage],
        tools: Sequence[ToolSpec],
        context: str,
    ) -> LlmReply:
        raise LlmUnavailableError("The AI assistant is switched off on this server.")


FAKE_ANSWER = (
    "This is SpendScope's development assistant. No AI provider is connected yet, so it "
    "cannot read your records or answer questions."
)
# A rough count for the fake's usage figures, so the limits can be tried out.
CHARACTERS_PER_TOKEN = 4


# The fake drafts only what these two patterns catch; a real model understands far more.
_FAKE_EXPENSE = re.compile(
    r"^(?:spent|paid)\s+(?:rs\.?|inr|₹)?\s*(?P<amount>\d+(?:\.\d{1,2})?)"
    r"(?:\s+(?:on|for)\s+(?P<category>.+?))?(?:\s+(?:at|to)\s+(?P<merchant>.+?))?[.!]?$",
    re.IGNORECASE,
)
_FAKE_INCOME = re.compile(
    r"^(?:received|earned|got)\s+(?:rs\.?|inr|₹)?\s*(?P<amount>\d+(?:\.\d{1,2})?)"
    r"(?:\s+(?:for|as)\s+(?P<category>.+?))?(?:\s+from\s+(?P<merchant>.+?))?[.!]?$",
    re.IGNORECASE,
)
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
FAKE_DRAFT_TOOL = "propose_transaction"


def _fake_draft(text: str, context: str) -> dict[str, Any] | None:
    """Draft arguments for "Spent 450 on groceries at Fresh Mart" or "Received 5000 for
    salary from Acme", dated today (from the context line)."""
    for kind, pattern in (("expense", _FAKE_EXPENSE), ("income", _FAKE_INCOME)):
        match = pattern.match(" ".join(text.split()))
        if match:
            today = _ISO_DATE.search(context)
            arguments: dict[str, Any] = {
                "type": kind,
                "amount": match["amount"],
                "occurred_on": today.group() if today else date.today().isoformat(),
            }
            if match["category"]:
                arguments["category"] = match["category"]
            if match["merchant"]:
                arguments["merchant"] = match["merchant"]
            return arguments
    return None


class FakeLlmClient:
    """Development stand-in with estimated token counts: the same answer every time, or a
    transaction draft for a message such as "Spent 450 on groceries" (see `_fake_draft`).
    When the category is not one of the user's, it drafts again without one, as a real
    model would correct itself."""

    name = "fake"

    def __init__(self, model: str) -> None:
        self.model = model

    def reply(
        self,
        instructions: str,
        messages: Sequence[LlmMessage],
        tools: Sequence[ToolSpec],
        context: str,
    ) -> LlmReply:
        characters = len(instructions) + len(context)
        characters += sum(len(message.content) for message in messages)
        last = messages[-1] if messages else None
        if last is not None and last.role == "tool" and len(messages) >= 2:
            call = messages[-2].tool_calls[0]
            result = last.tool_results[0]
            if result.is_error and "category" in call.arguments:
                retry = {key: value for key, value in call.arguments.items() if key != "category"}
                return self._calling(retry, len(messages), characters)
            return self._answer(_fake_draft_answer(result), characters)
        draft = _fake_draft(last.content, context) if last and last.role == "user" else None
        if draft is not None and any(spec.name == FAKE_DRAFT_TOOL for spec in tools):
            return self._calling(draft, len(messages), characters)
        return self._answer(FAKE_ANSWER, characters)

    def _answer(self, text: str, characters: int) -> LlmReply:
        return LlmReply(
            text=text,
            stop_reason="end_turn",
            input_tokens=max(1, characters // CHARACTERS_PER_TOKEN),
            output_tokens=max(1, len(text) // CHARACTERS_PER_TOKEN),
            model=self.model,
        )

    def _calling(self, arguments: dict[str, Any], number: int, characters: int) -> LlmReply:
        return LlmReply(
            text="",
            stop_reason="tool_use",
            input_tokens=max(1, characters // CHARACTERS_PER_TOKEN),
            output_tokens=10,
            model=self.model,
            tool_calls=(ToolCall(f"fake-{number}", FAKE_DRAFT_TOOL, arguments),),
        )


def _fake_draft_answer(result: ToolResult) -> str:
    content = json.loads(result.content)
    if result.is_error:
        return f"I couldn't draft that: {content.get('error', 'the draft was refused')}"
    draft = content["draft"]
    category = f" for {draft['category']}" if draft.get("category") else ""
    merchant = f" ({draft['merchant']})" if draft.get("merchant") else ""
    return (
        f"Here is a draft {draft['type']} of {draft['amount']} {draft['currency']}{category}"
        f"{merchant} on {draft['occurred_on']}. Check it and tap Save to add it; nothing is "
        "saved until you do."
    )


def get_llm_client() -> LlmClient:
    """The configured client. Call it as `llm.get_llm_client()`, so tests can replace it."""
    settings = get_settings()
    if settings.ai_provider == "gemini":
        return _gemini_client()
    if settings.ai_provider == "fake":
        return FakeLlmClient(settings.ai_model)
    return DisabledLlmClient()


@lru_cache(maxsize=1)
def _gemini_client() -> LlmClient:
    """One client per process, so its connections are reused between questions."""
    # Imported here: that module imports this one's types.
    from app.integrations.gemini import GeminiClient

    settings = get_settings()
    if settings.ai_api_key is None:
        raise LlmUnavailableError("The Gemini API is not configured.")
    return GeminiClient(settings.ai_api_key.get_secret_value(), settings.ai_model)
