"""The AI assistant's language model (D-10: provider not chosen yet; T-514).

`LlmClient` is the interface the assistant service uses, so a provider can be added or
swapped without touching the service. Until one is chosen there are two stand-ins:

- `FakeLlmClient` (AI_PROVIDER=fake, development only) always gives the same short answer.
- `DisabledLlmClient` (AI_PROVIDER=none, the default) never answers.

Tests replace `get_llm_client`. An adapter receives only what the service passes in, the
instructions and the conversation's own messages, and must never log message text
(docs/SECURITY.md §10). Tool calling arrives with the assistant's tools (M5B step 2, T-515).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from app.core.config import get_settings

# Why the model stopped: it finished, it hit its length limit, or it declined to answer.
StopReason = Literal["end_turn", "max_tokens", "refusal"]


class LlmUnavailableError(Exception):
    """The provider cannot answer now: switched off, unreachable, timed out or overloaded."""


@dataclass(frozen=True)
class LlmMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class LlmReply:
    text: str
    stop_reason: StopReason
    # As the provider reports them; the spending cap is counted from these (D-29).
    input_tokens: int
    output_tokens: int
    model: str


class LlmClient(Protocol):
    name: str

    def reply(self, instructions: str, messages: Sequence[LlmMessage]) -> LlmReply:
        """The model's answer to the last user message. Raise LlmUnavailableError if the
        provider cannot answer."""
        ...


class DisabledLlmClient:
    name = "none"

    def reply(self, instructions: str, messages: Sequence[LlmMessage]) -> LlmReply:
        raise LlmUnavailableError("The AI assistant is switched off on this server.")


FAKE_ANSWER = (
    "This is SpendScope's development assistant. No AI provider is connected yet, so it "
    "cannot read your records or answer questions."
)
# A rough count for the fake's usage figures, so the limits can be tried out.
CHARACTERS_PER_TOKEN = 4


class FakeLlmClient:
    """Development stand-in: the same answer every time, with estimated token counts."""

    name = "fake"

    def __init__(self, model: str) -> None:
        self.model = model

    def reply(self, instructions: str, messages: Sequence[LlmMessage]) -> LlmReply:
        characters = len(instructions) + sum(len(message.content) for message in messages)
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
