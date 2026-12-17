"""Provider-neutral normalization for Chat Completions tool-call responses.

This is a strict boundary: malformed or ambiguous provider payloads are rejected
before any tool dispatcher can observe them. Raw arguments are never logged here.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping


class ProviderProtocolError(ValueError):
    """Provider response violates the normalized tool-call contract."""


@dataclass(frozen=True, slots=True)
class NormalizedToolCall:
    call_id: str
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class NormalizedAssistantTurn:
    content: str | None
    tool_calls: tuple[NormalizedToolCall, ...]
    finish_reason: str | None


@dataclass(frozen=True, slots=True)
class NormalizedToolResult:
    call_id: str
    content: str
    is_error: bool = False


def normalize_chat_completion(payload: Mapping[str, Any]) -> NormalizedAssistantTurn:
    """Normalize one Chat Completions choice without guessing missing fields."""
    if not isinstance(payload, Mapping):
        raise ProviderProtocolError("completion must be an object")
    choices = payload.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise ProviderProtocolError("exactly one completion choice is required")
    choice = choices[0]
    if not isinstance(choice, Mapping):
        raise ProviderProtocolError("completion choice must be an object")
    message = choice.get("message")
    if not isinstance(message, Mapping) or message.get("role") != "assistant":
        raise ProviderProtocolError("assistant message is required")
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise ProviderProtocolError("assistant content must be text or null")
    raw_calls = message.get("tool_calls", [])
    if not isinstance(raw_calls, list):
        raise ProviderProtocolError("tool_calls must be a list")
    calls: list[NormalizedToolCall] = []
    seen: set[str] = set()
    for raw in raw_calls:
        if not isinstance(raw, Mapping):
            raise ProviderProtocolError("tool call must be an object")
        call_id = raw.get("id")
        function = raw.get("function")
        if not isinstance(call_id, str) or not call_id.strip() or call_id in seen:
            raise ProviderProtocolError("tool call ID is missing or duplicated")
        if not isinstance(function, Mapping):
            raise ProviderProtocolError("tool function is missing")
        name = function.get("name")
        encoded = function.get("arguments")
        if not isinstance(name, str) or not name.strip():
            raise ProviderProtocolError("tool function name is missing")
        if isinstance(encoded, str):
            try:
                arguments = json.loads(encoded)
            except json.JSONDecodeError as exc:
                raise ProviderProtocolError("tool arguments are malformed or truncated") from exc
        else:
            raise ProviderProtocolError("tool arguments must be JSON text")
        if not isinstance(arguments, dict):
            raise ProviderProtocolError("tool arguments must decode to an object")
        seen.add(call_id)
        calls.append(NormalizedToolCall(call_id, name, arguments))
    finish_reason = choice.get("finish_reason")
    if finish_reason is not None and not isinstance(finish_reason, str):
        raise ProviderProtocolError("finish_reason must be text or null")
    if calls and finish_reason not in {"tool_calls", None}:
        raise ProviderProtocolError("tool calls conflict with finish_reason")
    return NormalizedAssistantTurn(content, tuple(calls), finish_reason)


def associate_tool_results(
    calls: tuple[NormalizedToolCall, ...],
    results: list[Mapping[str, Any]],
) -> tuple[NormalizedToolResult, ...]:
    """Associate results by exact call ID; reject missing, duplicate or foreign IDs."""
    expected = {call.call_id for call in calls}
    if len(expected) != len(calls):
        raise ProviderProtocolError("normalized tool call IDs are not unique")
    associated: dict[str, NormalizedToolResult] = {}
    for result in results:
        if not isinstance(result, Mapping):
            raise ProviderProtocolError("tool result must be an object")
        call_id, content = result.get("tool_call_id"), result.get("content")
        if call_id not in expected or call_id in associated:
            raise ProviderProtocolError("tool result has unknown or duplicate call ID")
        if not isinstance(content, str):
            raise ProviderProtocolError("tool result content must be text")
        is_error = result.get("is_error", False)
        if not isinstance(is_error, bool):
            raise ProviderProtocolError("tool result is_error must be Boolean")
        associated[call_id] = NormalizedToolResult(call_id, content, is_error)
    if set(associated) != expected:
        raise ProviderProtocolError("one result is required for every tool call")
    return tuple(associated[call.call_id] for call in calls)
