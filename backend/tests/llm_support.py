"""A stand-in for the AI provider, so tests decide what the model says and which tools it
calls."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.integrations.llm import (
    LlmMessage,
    LlmReply,
    LlmUnavailableError,
    StopReason,
    ToolCall,
    ToolSpec,
)

DEFAULT_ANSWER = "You spent ₹1,250.00 on groceries."
DEFAULT_INPUT_TOKENS = 100
DEFAULT_OUTPUT_TOKENS = 20


@dataclass(frozen=True)
class Call:
    """What one request to the model contained."""

    instructions: str
    messages: list[LlmMessage]
    tools: list[ToolSpec]
    context: str


class ScriptedLlmClient:
    """Gives the queued replies in order, then DEFAULT_ANSWER; records every request."""

    name = "scripted"

    def __init__(self) -> None:
        self._queue: list[LlmReply | LlmUnavailableError] = []
        self.calls: list[Call] = []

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

    def call_tools(self, *calls: tuple[str, dict[str, Any]], text: str = "") -> None:
        """Queue a turn in which the model asks for these tools: (name, arguments)."""
        tool_calls = tuple(
            ToolCall(id=f"call-{len(self._queue)}-{index}", name=name, arguments=arguments)
            for index, (name, arguments) in enumerate(calls)
        )
        self._queue.append(
            LlmReply(
                text,
                "tool_use",
                DEFAULT_INPUT_TOKENS,
                DEFAULT_OUTPUT_TOKENS,
                model="test-model",
                tool_calls=tool_calls,
            )
        )

    def fail(self) -> None:
        self._queue.append(LlmUnavailableError("scripted provider failure"))

    def reply(
        self,
        instructions: str,
        messages: Sequence[LlmMessage],
        tools: Sequence[ToolSpec],
        context: str,
    ) -> LlmReply:
        self.calls.append(Call(instructions, list(messages), list(tools), context))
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

    def tool_results(self, call_index: int = -1) -> list[str]:
        """The tool results the model was given in that request, as JSON text."""
        return [
            result.content
            for message in self.calls[call_index].messages
            for result in message.tool_results
        ]
