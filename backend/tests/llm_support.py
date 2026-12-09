"""A stand-in for the AI provider, so tests decide what the model answers."""

from collections.abc import Sequence

from app.integrations.llm import LlmMessage, LlmReply, LlmUnavailableError, StopReason

DEFAULT_ANSWER = "You spent ₹1,250.00 on groceries."
DEFAULT_INPUT_TOKENS = 100
DEFAULT_OUTPUT_TOKENS = 20


class ScriptedLlmClient:
    """Gives the queued replies in order, then DEFAULT_ANSWER; records every call."""

    name = "scripted"

    def __init__(self) -> None:
        self._queue: list[LlmReply | LlmUnavailableError] = []
        self.calls: list[tuple[str, list[LlmMessage]]] = []

    def answer(
        self,
        text: str,
        *,
        stop_reason: StopReason = "end_turn",
        input_tokens: int = DEFAULT_INPUT_TOKENS,
        output_tokens: int = DEFAULT_OUTPUT_TOKENS,
    ) -> None:
        self._queue.append(
            LlmReply(text, stop_reason, input_tokens, output_tokens, model="test-model")
        )

    def fail(self) -> None:
        self._queue.append(LlmUnavailableError("scripted provider failure"))

    def reply(self, instructions: str, messages: Sequence[LlmMessage]) -> LlmReply:
        self.calls.append((instructions, list(messages)))
        item = self._queue.pop(0) if self._queue else None
        if isinstance(item, LlmUnavailableError):
            raise item
        return item or LlmReply(
            DEFAULT_ANSWER,
            "end_turn",
            DEFAULT_INPUT_TOKENS,
            DEFAULT_OUTPUT_TOKENS,
            model="test-model",
        )
