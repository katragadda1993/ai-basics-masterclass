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


def normalize_chat_completion(
    payload: Mapping[str, Any],
    *,
    max_argument_chars: int = 256_000,
    max_tool_calls: int = 128,
) -> NormalizedAssistantTurn:
    """Normalize one Chat Completions choice without guessing missing fields.

    Bounds and strict JSON decoding prevent oversized or ambiguous model output
    from crossing the tool-dispatch boundary.
    """
    for name, limit in (("max_argument_chars", max_argument_chars),
                        ("max_tool_calls", max_tool_calls)):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError(f"{name} must be a positive integer")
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
    if len(raw_calls) > max_tool_calls:
        raise ProviderProtocolError("tool call count limit exceeded")
    calls: list[NormalizedToolCall] = []
    seen: set[str] = set()

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ProviderProtocolError("tool arguments contain duplicate JSON keys")
            result[key] = value
        return result

    def reject_non_json_constant(value: str) -> None:
        raise ProviderProtocolError(f"tool arguments contain invalid JSON constant: {value}")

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
            if len(encoded) > max_argument_chars:
                raise ProviderProtocolError("tool argument limit exceeded")
            try:
                arguments = json.loads(
                    encoded,
                    object_pairs_hook=reject_duplicate_keys,
                    parse_constant=reject_non_json_constant,
                )
            except ProviderProtocolError:
                raise
            except (json.JSONDecodeError, RecursionError) as exc:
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
    # Public dataclasses and type hints do not enforce runtime types. Validate
    # untrusted identifiers before set/dict membership to prevent raw TypeError.
    if not isinstance(calls, tuple):
        raise ProviderProtocolError("tool calls must be a tuple")
    for call in calls:
        if not isinstance(call, NormalizedToolCall):
            raise ProviderProtocolError("tool call must be normalized")
        if not isinstance(call.call_id, str) or not call.call_id.strip():
            raise ProviderProtocolError("tool call ID must be non-empty text")
    expected = {call.call_id for call in calls}
    if len(expected) != len(calls):
        raise ProviderProtocolError("normalized tool call IDs are not unique")
    if not isinstance(results, list):
        raise ProviderProtocolError("tool results must be a list")
    associated: dict[str, NormalizedToolResult] = {}
    for result in results:
        if not isinstance(result, Mapping):
            raise ProviderProtocolError("tool result must be an object")
        call_id, content = result.get("tool_call_id"), result.get("content")
        if not isinstance(call_id, str) or not call_id.strip():
            raise ProviderProtocolError("tool result call ID must be non-empty text")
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

def assemble_chat_completion_stream(
    chunks: list[Mapping[str, Any]],
    *,
    max_chunks: int = 4096,
    max_content_chars: int = 1_000_000,
    max_argument_chars: int = 256_000,
    max_tool_calls: int = 128,
) -> NormalizedAssistantTurn:
    """Assemble decoded Chat Completions stream chunks into one strict turn.

    This function deliberately consumes already-decoded JSON chunk objects; it
    does not parse SSE framing or execute tools. Chunk, content and argument
    budgets prevent unbounded accumulation. Tool-call indices are transport
    ordering hints; the final result is sorted by index and validated through
    the same non-streaming contract.
    """
    for name, limit in (
        ("max_chunks", max_chunks),
        ("max_content_chars", max_content_chars),
        ("max_argument_chars", max_argument_chars),
        ("max_tool_calls", max_tool_calls),
    ):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if not isinstance(chunks, list) or len(chunks) > max_chunks:
        raise ProviderProtocolError("stream chunk limit exceeded or chunks are invalid")

    content_parts: list[str] = []
    content_size = 0
    calls: dict[int, dict[str, Any]] = {}
    finish_reason: str | None = None
    saw_finish = False

    for chunk in chunks:
        if not isinstance(chunk, Mapping):
            raise ProviderProtocolError("stream chunk must be an object")
        choices = chunk.get("choices")
        if not isinstance(choices, list) or len(choices) != 1:
            raise ProviderProtocolError("each stream chunk must contain exactly one choice")
        choice = choices[0]
        if not isinstance(choice, Mapping) or choice.get("index", 0) != 0:
            raise ProviderProtocolError("stream choice index must be zero")
        if saw_finish:
            raise ProviderProtocolError("stream contains data after finish_reason")
        delta = choice.get("delta")
        if not isinstance(delta, Mapping):
            raise ProviderProtocolError("stream delta must be an object")
        role = delta.get("role")
        if role is not None and role != "assistant":
            raise ProviderProtocolError("stream delta role must be assistant")
        text = delta.get("content")
        if text is not None:
            if not isinstance(text, str):
                raise ProviderProtocolError("stream content delta must be text")
            content_size += len(text)
            if content_size > max_content_chars:
                raise ProviderProtocolError("stream content limit exceeded")
            content_parts.append(text)

        raw_calls = delta.get("tool_calls", [])
        if not isinstance(raw_calls, list):
            raise ProviderProtocolError("stream tool_calls delta must be a list")
        for raw in raw_calls:
            if not isinstance(raw, Mapping):
                raise ProviderProtocolError("stream tool call delta must be an object")
            index = raw.get("index")
            if isinstance(index, bool) or not isinstance(index, int) or index < 0:
                raise ProviderProtocolError("stream tool call index must be non-negative")
            if index not in calls and len(calls) >= max_tool_calls:
                raise ProviderProtocolError("stream tool call count limit exceeded")
            state = calls.setdefault(index, {"id": None, "type": None, "name": "", "arguments": ""})
            call_id = raw.get("id")
            if call_id is not None:
                if not isinstance(call_id, str) or not call_id.strip():
                    raise ProviderProtocolError("stream tool call ID is invalid")
                if state["id"] is not None and state["id"] != call_id:
                    raise ProviderProtocolError("stream tool call ID changed")
                state["id"] = call_id
            call_type = raw.get("type")
            if call_type is not None:
                if call_type != "function" or state["type"] not in (None, call_type):
                    raise ProviderProtocolError("stream tool call type is invalid")
                state["type"] = call_type
            function = raw.get("function", {})
            if not isinstance(function, Mapping):
                raise ProviderProtocolError("stream function delta must be an object")
            name = function.get("name", "")
            arguments = function.get("arguments", "")
            if not isinstance(name, str) or not isinstance(arguments, str):
                raise ProviderProtocolError("stream function fragments must be text")
            state["name"] += name
            state["arguments"] += arguments
            if len(state["arguments"]) > max_argument_chars:
                raise ProviderProtocolError("stream tool argument limit exceeded")

        reason = choice.get("finish_reason")
        if reason is not None:
            if not isinstance(reason, str) or not reason:
                raise ProviderProtocolError("stream finish_reason is invalid")
            finish_reason = reason
            saw_finish = True

    if not saw_finish:
        raise ProviderProtocolError("stream ended without finish_reason")
    assembled_calls = []
    for index in sorted(calls):
        state = calls[index]
        if not state["id"] or not state["name"] or state["type"] != "function":
            raise ProviderProtocolError("stream ended with an incomplete tool call")
        assembled_calls.append({
            "id": state["id"],
            "type": "function",
            "function": {
                "name": state["name"],
                "arguments": state["arguments"],
            },
        })
    return normalize_chat_completion({
        "choices": [{
            "message": {
                "role": "assistant",
                "content": "".join(content_parts) or None,
                "tool_calls": assembled_calls,
            },
            "finish_reason": finish_reason,
        }]
    })




def normalize_responses_api(
    payload: Mapping[str, Any],
    *,
    max_argument_chars: int = 256_000,
    max_tool_calls: int = 128,
) -> NormalizedAssistantTurn:
    """Normalize a completed Responses API payload into the shared turn contract.

    Only completed function_call items are dispatchable. Incomplete responses,
    malformed output items, duplicate call IDs, and ambiguous JSON are rejected.
    This adapter intentionally does not infer tool execution from text content.
    """
    for name, limit in (("max_argument_chars", max_argument_chars),
                        ("max_tool_calls", max_tool_calls)):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if not isinstance(payload, Mapping):
        raise ProviderProtocolError("response must be an object")
    if payload.get("status") != "completed":
        raise ProviderProtocolError("Responses API payload is not completed")
    output = payload.get("output")
    if not isinstance(output, list):
        raise ProviderProtocolError("Responses API output must be a list")

    text_parts: list[str] = []
    calls: list[NormalizedToolCall] = []
    seen: set[str] = set()

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ProviderProtocolError("tool arguments contain duplicate JSON keys")
            result[key] = value
        return result

    def reject_non_json_constant(value: str) -> None:
        raise ProviderProtocolError(f"tool arguments contain invalid JSON constant: {value}")

    for item in output:
        if not isinstance(item, Mapping):
            raise ProviderProtocolError("Responses API output item must be an object")
        item_type = item.get("type")
        if item_type == "message":
            if item.get("role") != "assistant" or item.get("status", "completed") != "completed":
                raise ProviderProtocolError("only completed assistant messages are supported")
            content = item.get("content")
            if not isinstance(content, list):
                raise ProviderProtocolError("assistant message content must be a list")
            for part in content:
                if not isinstance(part, Mapping):
                    raise ProviderProtocolError("assistant content part must be an object")
                if part.get("type") == "output_text":
                    text = part.get("text")
                    if not isinstance(text, str):
                        raise ProviderProtocolError("output_text part must contain text")
                    text_parts.append(text)
                elif part.get("type") == "refusal":
                    raise ProviderProtocolError("refusal output cannot be dispatched")
        elif item_type == "function_call":
            call_id = item.get("call_id")
            name = item.get("name")
            encoded = item.get("arguments")
            if not isinstance(call_id, str) or not call_id.strip() or call_id in seen:
                raise ProviderProtocolError("tool call ID is missing or duplicated")
            if not isinstance(name, str) or not name.strip():
                raise ProviderProtocolError("tool function name is missing")
            if item.get("status", "completed") != "completed":
                raise ProviderProtocolError("function call is not completed")
            if not isinstance(encoded, str):
                raise ProviderProtocolError("tool arguments must be JSON text")
            if len(encoded) > max_argument_chars:
                raise ProviderProtocolError("tool argument limit exceeded")
            try:
                arguments = json.loads(
                    encoded,
                    object_pairs_hook=reject_duplicate_keys,
                    parse_constant=reject_non_json_constant,
                )
            except ProviderProtocolError:
                raise
            except (json.JSONDecodeError, RecursionError) as exc:
                raise ProviderProtocolError("tool arguments are malformed or truncated") from exc
            if not isinstance(arguments, dict):
                raise ProviderProtocolError("tool arguments must decode to an object")
            seen.add(call_id)
            calls.append(NormalizedToolCall(call_id, name, arguments))
            if len(calls) > max_tool_calls:
                raise ProviderProtocolError("tool call count limit exceeded")
        else:
            raise ProviderProtocolError("unsupported Responses API output item type")

    return NormalizedAssistantTurn(
        "".join(text_parts) or None,
        tuple(calls),
        "tool_calls" if calls else "stop",
    )
