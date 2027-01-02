"""Fail-closed structural validation for untrusted MCP tool results.

Tool output is data, never trusted instructions. This module deliberately validates
shape and size without interpreting text or executing embedded content.
"""
from __future__ import annotations

import json
from typing import Any, Mapping

from jsonschema import Draft202012Validator


class ToolResultRejected(ValueError):
    """An MCP tool result is malformed or exceeds the configured budget."""


_DEFAULT_MAX_BYTES = 1_048_576
_BLOCK_TYPES = {
    "text", "image", "audio", "resource", "resource_link",
    "embedded_resource",
}


def validate_tool_result(
    result: Any, *, max_bytes: int = _DEFAULT_MAX_BYTES,
    output_schema: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Return a detached JSON-safe result or reject it.

    The accepted envelope follows the MCP CallToolResult shape used by the
    platform's v1 SDK integration. Unknown top-level extension fields are kept
    when JSON-safe; unknown content block types are rejected to avoid silently
    passing malformed payloads into model context.
    """
    if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if not isinstance(result, Mapping):
        raise ToolResultRejected("tool result must be an object")

    content = result.get("content")
    if not isinstance(content, list):
        raise ToolResultRejected("tool result content must be an array")
    if "isError" in result and not isinstance(result["isError"], bool):
        raise ToolResultRejected("tool result isError must be boolean")
    if "structuredContent" in result and not isinstance(result["structuredContent"], Mapping):
        raise ToolResultRejected("structuredContent must be an object")
    if "_meta" in result and not isinstance(result["_meta"], Mapping):
        raise ToolResultRejected("tool result _meta must be an object")

    for index, block in enumerate(content):
        if not isinstance(block, Mapping):
            raise ToolResultRejected(f"content block {index} must be an object")
        kind = block.get("type")
        if kind not in _BLOCK_TYPES:
            raise ToolResultRejected(f"content block {index} has unsupported type")
        if kind == "text" and not isinstance(block.get("text"), str):
            raise ToolResultRejected(f"content block {index} text must be a string")
        if kind in {"image", "audio"}:
            data_key = "data"
            mime_key = "mimeType" if kind == "image" else "mimeType"
            if not isinstance(block.get(data_key), str) or not isinstance(block.get(mime_key), str):
                raise ToolResultRejected(f"content block {index} has invalid media fields")
        if kind == "resource" and not isinstance(block.get("resource"), Mapping):
            raise ToolResultRejected(f"content block {index} resource must be an object")
        if kind == "resource_link":
            if not isinstance(block.get("uri"), str) or not isinstance(block.get("name"), str):
                raise ToolResultRejected(f"content block {index} resource link is invalid")
        if kind == "embedded_resource" and not isinstance(block.get("resource"), Mapping):
            raise ToolResultRejected(f"content block {index} embedded resource is invalid")

    try:
        encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ToolResultRejected("tool result is not valid JSON data") from exc
    if len(encoded.encode("utf-8")) > max_bytes:
        raise ToolResultRejected("tool result exceeds configured size limit")

    if output_schema is not None:
        if not isinstance(output_schema, Mapping):
            raise ToolResultRejected("tool outputSchema must be an object")
        schema = dict(output_schema)
        pending = [schema]
        visited = 0
        while pending:
            node = pending.pop()
            visited += 1
            if visited > 20_000:
                raise ToolResultRejected("tool outputSchema exceeds the node limit")
            if isinstance(node, Mapping):
                for key in ("$ref", "$dynamicRef"):
                    reference = node.get(key)
                    if reference is not None and (
                        not isinstance(reference, str) or not reference.startswith("#")
                    ):
                        raise ToolResultRejected("external outputSchema references are forbidden")
                pending.extend(node.values())
            elif isinstance(node, list):
                pending.extend(node)
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:
            raise ToolResultRejected("tool outputSchema is invalid") from exc
        structured = result.get("structuredContent")
        if not isinstance(structured, Mapping):
            raise ToolResultRejected(
                "tool declares outputSchema but result has no structuredContent object"
            )
        errors = list(Draft202012Validator(schema).iter_errors(structured))
        if errors:
            first = errors[0]
            location = ".".join(str(part) for part in first.absolute_path) or "$"
            raise ToolResultRejected(
                f"structuredContent violates outputSchema at {location}"
            )

    # Detach from server-owned mutable objects before returning to orchestration.
    return json.loads(encoded)


def untrusted_tool_context(result: Mapping[str, Any]) -> dict[str, Any]:
    """Explicitly label validated output as untrusted data for prompt assembly."""
    return {
        "trust": "untrusted_tool_output",
        "instructions_allowed": False,
        "result": dict(result),
    }
