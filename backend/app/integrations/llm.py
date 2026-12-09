"""The AI assistant's language model (D-10: provider not chosen yet; T-514).

`LlmClient` is the interface the assistant service uses, so a provider can be added or
swapped without touching the service. Until one is chosen there are two stand-ins:

- `FakeLlmClient` (AI_PROVIDER=fake, development only) always gives the same short answer.
- `DisabledLlmClient` (AI_PROVIDER=none, the default) never answers.

Tests replace `get_llm_client`. An adapter receives only what the service passes in: the
instructions, the conversation's messages, the tool definitions and a short context line.
It must never log message text or tool results (docs/SECURITY.md §10).

The types are provider-neutral. Tool calls come back on an assistant message, and their
results go to the model in a message of role "tool"; each adapter converts these to its
provider's format.
"""

from collections.abc import Sequence
from dataclasses import dataclass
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


class FakeLlmClient:
    """Development stand-in: the same answer every time, with estimated token counts. It
    never calls tools."""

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
        return LlmReply(
            text=FAKE_ANSWER,
            stop_reason="end_turn",
            input_tokens=max(1, characters // CHARACTERS_PER_TOKEN),
            output_tokens=max(1, len(FAKE_ANSWER) // CHARACTERS_PER_TOKEN),
            model=self.model,
        )


def get_llm_client() -> LlmClient:
    """The configured client. Call it as `llm.get_llm_client()`, so tests can replace it."""
    settings = get_settings()
    if settings.ai_provider == "fake":
        return FakeLlmClient(settings.ai_model)
    return DisabledLlmClient()
