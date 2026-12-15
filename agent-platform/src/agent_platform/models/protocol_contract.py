"""Provider-neutral normalization and validation for chat tool-call responses.

This module is deliberately transport-agnostic. Provider adapters normalize their
wire payloads here; malformed or truncated arguments fail closed before dispatch.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


class ProviderProtocolError(ValueError):
    """A provider response cannot be safely interpreted."""


@dataclass(frozen=True, slots=True)
class NormalizedToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True, slots=True)
class NormalizedAssistantTurn:
    content: str | None
    tool_calls: tuple[NormalizedToolCall, ...]
    finish_reason: str | None


_MAX_ARGUMENT_BYTES = 64 * 1024
_MAX_ARGUMENT_DEPTH = 32
_MAX_ARGUMENT_NODES = 10_000


def _validate_argument_budget(value: object) -> None:
    """Bound parsed JSON complexity before schema validation or tool dispatch."""
    stack: list[tuple[object, int]] = [(value, 0)]
    nodes = 0
    while stack:
        current, depth = stack.pop()
        nodes += 1
        if nodes > _MAX_ARGUMENT_NODES:
            raise ProviderProtocolError("tool arguments exceed the node limit")
        if depth > _MAX_ARGUMENT_DEPTH:
            raise ProviderProtocolError("tool arguments exceed the nesting limit")
        if isinstance(current, dict):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)


def normalize_chat_completion(payload: object) -> NormalizedAssistantTurn:
    """Normalize an OpenAI Chat-Completions-shaped response without trusting it."""
    if not isinstance(payload, dict):
        raise ProviderProtocolError("completion must be an object")
    choices = payload.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ProviderProtocolError("completion must contain exactly one choice")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict):
        raise ProviderProtocolError("choice message is missing")
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise ProviderProtocolError("message content must be text or null")
    reason = choice.get("finish_reason")
    if reason is not None and not isinstance(reason, str):
        raise ProviderProtocolError("finish_reason must be text or null")
    raw_calls = message.get("tool_calls", [])
    if not isinstance(raw_calls, list):
        raise ProviderProtocolError("tool_calls must be a list")
    if len(raw_calls) > 128:
        raise ProviderProtocolError("tool_calls exceeds the per-turn limit")
    calls: list[NormalizedToolCall] = []
    seen: set[str] = set()
    for raw in raw_calls:
        if not isinstance(raw, dict):
            raise ProviderProtocolError("tool call must be an object")
        if raw.get("type") != "function":
            raise ProviderProtocolError("tool call type must be function")
        call_id = raw.get("id")
        function = raw.get("function")
        if (
            not isinstance(call_id, str)
            or not call_id
            or len(call_id) > 256
            or call_id in seen
        ):
            raise ProviderProtocolError("tool call id is missing, oversized or duplicated")
        if not isinstance(function, dict):
            raise ProviderProtocolError("tool call function is missing")
        name, encoded = function.get("name"), function.get("arguments")
        if (
            not isinstance(name, str)
            or not name
            or len(name) > 256
            or any(ord(character) < 32 or ord(character) == 127 for character in name)
            or not isinstance(encoded, str)
        ):
            raise ProviderProtocolError("tool call name/arguments are malformed")
        if len(encoded.encode("utf-8")) > _MAX_ARGUMENT_BYTES:
            raise ProviderProtocolError("tool arguments exceed the byte limit")
        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            parsed: dict[str, Any] = {}
            for key, value in pairs:
                if key in parsed:
                    raise ProviderProtocolError("tool arguments contain duplicate object keys")
                parsed[key] = value
            return parsed

        def reject_non_finite(value: str) -> None:
            raise ProviderProtocolError("tool arguments contain a non-standard numeric constant")

        try:
            arguments = json.loads(
                encoded,
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=reject_non_finite,
            )
        except ProviderProtocolError:
            raise
        except (json.JSONDecodeError, TypeError, RecursionError) as exc:
            raise ProviderProtocolError("tool arguments are malformed or truncated") from exc
        if not isinstance(arguments, dict):
            raise ProviderProtocolError("tool arguments must decode to an object")
        _validate_argument_budget(arguments)
        seen.add(call_id)
        calls.append(NormalizedToolCall(call_id, name, arguments))
    if calls and reason not in ("tool_calls", "function_call", None):
        raise ProviderProtocolError("tool calls conflict with finish reason")
    return NormalizedAssistantTurn(content, tuple(calls), reason)


def validate_tool_result_association(
    requested_ids: tuple[str, ...], returned_ids: tuple[str, ...]
) -> None:
    """Require one result per requested call, preserving IDs and cardinality."""
    if len(set(requested_ids)) != len(requested_ids):
        raise ProviderProtocolError("requested tool call IDs are not unique")
    if len(set(returned_ids)) != len(returned_ids):
        raise ProviderProtocolError("tool result IDs are not unique")
    if set(requested_ids) != set(returned_ids):
        raise ProviderProtocolError("tool results do not match requested call IDs")
