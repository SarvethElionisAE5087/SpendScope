"""Google's Gemini Developer API, the assistant's language model (D-10, T-514).

The model is `gemini-3.5-flash-lite`, with an API key from Google AI Studio. On the free
tier, Google's terms (read 2026-12-13) let it use prompts and answers to improve its
products, with human review, and say: "Do not submit sensitive, confidential, or personal
information to the Unpaid Services." So the free tier is for development and tests with
invented data. The app refuses it in production (zero prices, `app/core/config.py`); real
users need the paid tier.

Called through the REST API, `POST {GEMINI_API}models/{model}:generateContent`, with
httpx; no SDK. The key goes in the `x-goog-api-key` header, never in the URL.

Gemini 3 models return a thought signature with a function call; it must go back with that
call in the next request, so it travels on `ToolCall.signature`.

Never logs message text, tool arguments or tool results (docs/SECURITY.md §10): only the
HTTP status and Google's error status or finish reason.
"""

import json
import logging
import uuid
from collections.abc import Sequence
from typing import Any

import httpx

from app.integrations.llm import (
    LlmMessage,
    LlmReply,
    LlmUnavailableError,
    StopReason,
    ToolCall,
    ToolResult,
    ToolSpec,
)

logger = logging.getLogger(__name__)

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/"
# Answers are meant to be short (the instructions say so); this only stops a runaway one.
# It includes the model's thinking, which is "minimal" by default on this model.
MAX_OUTPUT_TOKENS = 1024
# Per model call. A question makes at most six (MAX_MODEL_CALLS) and the app waits 90 s.
TIMEOUT = httpx.Timeout(15.0, connect=5.0)
# Fits ai_messages.model and ai_usage.model.
MODEL_NAME_LENGTH = 60
# Given to a tool instead of arguments that are not a JSON object, so that the tool turns
# the call down and the model can try again.
UNREADABLE_ARGUMENTS = "arguments_were_not_a_json_object"
# The ID given to a call that came without one; such IDs are never sent back to Google.
LOCAL_ID_PREFIX = "local-"

# Google withheld the answer: shown as the fixed "I can't help with that".
_WITHHELD = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "LANGUAGE",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "IMAGE_RECITATION",
    }
)


class GeminiClient:
    name = "gemini"

    def __init__(
        self, api_key: str, model: str, *, transport: httpx.BaseTransport | None = None
    ) -> None:
        self.model = model
        self._http = httpx.Client(
            base_url=GEMINI_API,
            headers={"x-goog-api-key": api_key},
            timeout=TIMEOUT,
            transport=transport,
        )

    def reply(
        self,
        instructions: str,
        messages: Sequence[LlmMessage],
        tools: Sequence[ToolSpec],
        context: str,
    ) -> LlmReply:
        # The instructions and tools never change, so Google can cache them; the context
        # (today's date) comes after them. No temperature: Gemini 3.5 ignores it.
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": instructions}, {"text": context}]},
            "contents": _contents(messages),
            "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS},
        }
        if tools:
            body["tools"] = [{"functionDeclarations": [_declaration(spec) for spec in tools]}]
        try:
            response = self._http.post(f"models/{self.model}:generateContent", json=body)
        except httpx.HTTPError as exc:
            logger.warning("Gemini API unreachable", extra={"reason": type(exc).__name__})
            raise LlmUnavailableError("The Gemini API could not be reached.") from exc

        if response.status_code != 200:
            # 429 (a rate limit; the free tier's are low) and 5xx pass; anything else means
            # the setup is wrong (key, model name) and needs a person.
            passing = response.status_code == 429 or response.status_code >= 500
            logger.log(
                logging.WARNING if passing else logging.ERROR,
                "Gemini API request failed",
                extra={"status_code": response.status_code, "error_code": _error_status(response)},
            )
            raise LlmUnavailableError(f"The Gemini API answered {response.status_code}.")
        try:
            data = response.json()
            finish_reason = _finish_reason(data)
            reply = _reply(data, self.model)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            logger.error("Gemini API sent an unreadable reply")
            raise LlmUnavailableError("The Gemini API sent an unreadable reply.") from exc
        if finish_reason == "MISSING_THOUGHT_SIGNATURE":
            # A bug here: a signature was not sent back with its call.
            logger.error("Gemini API refused the request", extra={"error_code": finish_reason})
            raise LlmUnavailableError("A thought signature was missing.")
        return reply


def _declaration(spec: ToolSpec) -> dict[str, Any]:
    # parametersJsonSchema takes JSON Schema as the tools state it, additionalProperties
    # included; `parameters` takes only a subset.
    return {
        "name": spec.name,
        "description": spec.description,
        "parametersJsonSchema": spec.parameters,
    }


def _contents(messages: Sequence[LlmMessage]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    names: dict[str, str] = {}
    for message in messages:
        if message.role == "tool":
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": _function_response(
                                result, names.get(result.call_id, "")
                            )
                        }
                        for result in message.tool_results
                    ],
                }
            )
        elif message.role == "assistant":
            parts: list[dict[str, Any]] = [{"text": message.content}] if message.content else []
            for call in message.tool_calls:
                names[call.id] = call.name
                part: dict[str, Any] = {
                    "functionCall": {"name": call.name, "args": call.arguments} | _id(call.id)
                }
                if call.signature:
                    part["thoughtSignature"] = call.signature
                parts.append(part)
            contents.append({"role": "model", "parts": parts or [{"text": ""}]})
        else:
            contents.append({"role": "user", "parts": [{"text": message.content}]})
    return contents


def _function_response(result: ToolResult, name: str) -> dict[str, Any]:
    """The tool's JSON result, as the object Gemini expects. A refused call is already
    `{"error": ...}`, which is how Gemini expects a failed call."""
    value = json.loads(result.content)
    response = value if isinstance(value, dict) else {"result": value}
    return {"name": name, "response": response} | _id(result.call_id)


def _id(call_id: str) -> dict[str, str]:
    return {} if call_id.startswith(LOCAL_ID_PREFIX) else {"id": call_id}


def _finish_reason(data: dict[str, Any]) -> str | None:
    candidates = data.get("candidates") or []
    return str(candidates[0].get("finishReason")) if candidates else None


def _reply(data: dict[str, Any], model: str) -> LlmReply:
    usage = data.get("usageMetadata") or {}
    # Thinking is billed as output.
    input_tokens = int(usage.get("promptTokenCount") or 0)
    input_tokens += int(usage.get("toolUsePromptTokenCount") or 0)
    output_tokens = int(usage.get("candidatesTokenCount") or 0)
    output_tokens += int(usage.get("thoughtsTokenCount") or 0)
    name = str(data.get("modelVersion") or model)[:MODEL_NAME_LENGTH]

    candidates = data.get("candidates") or []
    blocked = (data.get("promptFeedback") or {}).get("blockReason")
    if blocked or (candidates and candidates[0].get("finishReason") in _WITHHELD):
        # The question (or a tool result), or the answer, was blocked.
        return LlmReply("", "refusal", input_tokens, output_tokens, model=name)
    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    text = "".join(
        str(part["text"]) for part in parts if "text" in part and not part.get("thought")
    )
    calls = tuple(_tool_call(part) for part in parts if "functionCall" in part)
    stop_reason: StopReason = "end_turn"
    if calls:
        stop_reason = "tool_use"
    elif candidates[0].get("finishReason") == "MAX_TOKENS":
        stop_reason = "max_tokens"
    return LlmReply(text, stop_reason, input_tokens, output_tokens, model=name, tool_calls=calls)


def _tool_call(part: dict[str, Any]) -> ToolCall:
    call = part["functionCall"]
    arguments = call.get("args")
    if arguments is None:
        arguments = {}  # a tool without parameters
    if not isinstance(arguments, dict):
        arguments = {UNREADABLE_ARGUMENTS: True}
    signature = part.get("thoughtSignature")
    return ToolCall(
        id=str(call.get("id") or f"{LOCAL_ID_PREFIX}{uuid.uuid4().hex}"),
        name=str(call["name"]),
        arguments=arguments,
        signature=str(signature) if signature else None,
    )


def _error_status(response: httpx.Response) -> str | None:
    """Google's error status, such as `RESOURCE_EXHAUSTED` or `PERMISSION_DENIED`."""
    try:
        data = response.json()
    except ValueError:
        return None
    error = data.get("error") if isinstance(data, dict) else None
    status = error.get("status") if isinstance(error, dict) else None
    return str(status)[:60] if status else None
