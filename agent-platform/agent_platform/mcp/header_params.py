"""MCP 2026-07-28 x-mcp-header schema validation and extraction."""
from __future__ import annotations

import base64
import re
from collections.abc import Mapping
from typing import Any

_HEADER_TOKEN = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")
_SAFE_INTEGER = 2**53 - 1


def encode_header_value(value: str) -> str:
    """Return a visible-ASCII HTTP field value, using the MCP sentinel as needed."""
    if not isinstance(value, str):
        raise ValueError("MCP header value must be a string")
    safe = all(char == "\t" or 0x20 <= ord(char) <= 0x7E for char in value)
    sentinel = value.startswith("=?base64?") and value.endswith("?=")
    if safe and not sentinel:
        return value
    payload = base64.b64encode(value.encode("utf-8")).decode("ascii")
    return f"=?base64?{payload}?="


def header_annotations(schema: Mapping[str, Any]) -> list[tuple[tuple[str, ...], str, str]]:
    """Validate annotations; only properties-only paths from the root are allowed."""
    found: list[tuple[tuple[str, ...], str, str]] = []
    names: set[str] = set()

    def visit(node: Any, path: tuple[str, ...], reachable: bool) -> None:
        if isinstance(node, list):
            for child in node:
                visit(child, path, False)
            return
        if not isinstance(node, dict):
            return
        if "x-mcp-header" in node:
            name, primitive = node["x-mcp-header"], node.get("type")
            if not reachable or not path:
                raise ValueError("x-mcp-header must be on a statically reachable property")
            if not isinstance(primitive, str) or primitive not in {"string", "integer", "boolean"}:
                raise ValueError("x-mcp-header supports only string, integer and boolean")
            if not isinstance(name, str) or not name or not _HEADER_TOKEN.fullmatch(name):
                raise ValueError("x-mcp-header must be a valid non-empty HTTP token")
            folded = name.casefold()
            if folded in names:
                raise ValueError("x-mcp-header names must be case-insensitively unique")
            names.add(folded)
            found.append((path, name, primitive))
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                for prop, child in value.items():
                    if not isinstance(prop, str):
                        raise ValueError("JSON Schema property names must be strings")
                    visit(child, path + (prop,), reachable)
            elif isinstance(value, (dict, list)):
                # An annotation reached through items, $ref, composition, or any
                # non-properties keyword is invalid by the MCP extension contract.
                visit(value, path, False)

    visit(schema, (), True)
    return found


def extract_parameter_headers(
    schema: Mapping[str, Any], arguments: Mapping[str, Any]
) -> dict[str, str]:
    """Build safe Mcp-Param-* headers; missing and null values are omitted."""
    result: dict[str, str] = {}
    for path, name, primitive in header_annotations(schema):
        value: Any = arguments
        for part in path:
            if not isinstance(value, Mapping) or part not in value:
                value = None
                break
            value = value[part]
        if value is None:
            continue
        if primitive == "string":
            if not isinstance(value, str):
                raise ValueError(f"{'.'.join(path)} must be a string")
            rendered = value
        elif primitive == "boolean":
            if not isinstance(value, bool):
                raise ValueError(f"{'.'.join(path)} must be a boolean")
            rendered = "true" if value else "false"
        else:
            if isinstance(value, bool) or not isinstance(value, int) or abs(value) > _SAFE_INTEGER:
                raise ValueError(f"{'.'.join(path)} must be a safe integer")
            rendered = str(value)
        result[f"Mcp-Param-{name}"] = encode_header_value(rendered)
    return result
