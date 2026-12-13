"""Strict, provider-neutral validation for normalized chat tool-call payloads.

Adapters normalize provider-specific responses into this boundary before orchestration.
No tool is dispatched from an unvalidated or partially assembled response.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


class ProviderProtocolError(ValueError):
    """The provider response violates the normalized tool-call contract."""


@dataclass(frozen=True, slots=True)
class NormalizedToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


def parse_tool_calls(payload: object) -> tuple[NormalizedToolCall, ...]:
    """Parse a normalized Chat Completions message; reject ambiguity and truncation."""
    if not isinstance(payload, dict):
        raise ProviderProtocolError("Response must be an object")
    choices = payload.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise ProviderProtocolError("Expected exactly one normalized choice")
    choice = choices[0]
    message = choice.get("message") if isinstance(choice, dict) else None
    if not isinstance(message, dict):
        raise ProviderProtocolError("Missing assistant message")
    raw_calls = message.get("tool_calls", [])
    if not isinstance(raw_calls, list):
        raise ProviderProtocolError("tool_calls must be a list")
    calls: list[NormalizedToolCall] = []
    seen: set[str] = set()
    for raw in raw_calls:
        if not isinstance(raw, dict):
            raise ProviderProtocolError("Tool call must be an object")
        call_id = raw.get("id")
        function = raw.get("function")
        if not isinstance(call_id, str) or not call_id or call_id in seen:
            raise ProviderProtocolError("Tool call ID is missing or duplicated")
        if not isinstance(function, dict):
            raise ProviderProtocolError("Tool function is missing")
        name, encoded = function.get("name"), function.get("arguments")
        if not isinstance(name, str) or not name or len(name) > 200:
            raise ProviderProtocolError("Tool name is invalid")
        if not isinstance(encoded, str) or len(encoded) > 65536:
            raise ProviderProtocolError("Tool arguments are missing or oversized")
        try:
            arguments = json.loads(encoded)
        except (json.JSONDecodeError, RecursionError) as exc:
            raise ProviderProtocolError("Tool arguments are malformed or truncated") from exc
        if not isinstance(arguments, dict):
            raise ProviderProtocolError("Tool arguments must decode to an object")
        seen.add(call_id)
        calls.append(NormalizedToolCall(call_id, name, arguments))
    return tuple(calls)


def validate_tool_result_association(
    calls: tuple[NormalizedToolCall, ...], results: list[dict[str, object]]
) -> None:
    """Require exactly one result for each call ID; reject orphaned/duplicate results."""
    expected = {call.call_id for call in calls}
    actual: list[str] = []
    for result in results:
        call_id = result.get("tool_call_id")
        if not isinstance(call_id, str) or not call_id:
            raise ProviderProtocolError("Tool result has no call ID")
        actual.append(call_id)
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise ProviderProtocolError("Tool results do not match the outstanding call IDs")
