"""Read-only MCP SDK v2 compatibility probe.

This experiment deliberately discovers metadata only. It never invokes tools.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
from typing import Any

from jsonschema import Draft202012Validator, SchemaError
from mcp import Client, StdioServerParameters


def _catalog_value(value: Any) -> Any:
    """Convert SDK/Pydantic catalog values to deterministic JSON data."""
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("catalog contains a non-finite number")
        return value
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise ValueError("catalog object keys must be strings")
        return {key: _catalog_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_catalog_value(item) for item in value]
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return _catalog_value(model_dump(mode="json", exclude_none=True))
    raise ValueError("catalog contains an unsupported non-JSON value")


def validate_timeout(value: float) -> float:
    """Require a finite, positive deadline no greater than five minutes."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("timeout must be finite and in (0, 300]")
    if not math.isfinite(value) or not 0 < value <= 300:
        raise ValueError("timeout must be finite and in (0, 300]")
    return float(value)


def validate_catalog_schemas(tools: list[Any]) -> list[dict[str, str]]:
    """Validate advertised input/output JSON Schemas without echoing schema data."""
    invalid: list[dict[str, str]] = []
    for tool in tools:
        schemas = [("input", tool.input_schema)]
        output_schema = getattr(tool, "output_schema", None)
        if output_schema is not None:
            schemas.append(("output", output_schema))
        for schema_kind, schema in schemas:
            try:
                # Bound untrusted input before jsonschema performs recursive validation.
                _validate_catalog_bounds(schema)
                _validate_catalog_size(schema)
                Draft202012Validator.check_schema(schema)
            except (SchemaError, ValueError, RecursionError) as exc:
                invalid.append({
                    "tool": tool.name,
                    "schema": schema_kind,
                    "error": type(exc).__name__,
                })
    return invalid


def _validate_catalog_bounds(value: Any, *, max_depth: int = 64, max_nodes: int = 20_000) -> None:
    """Bound untrusted SDK catalog metadata before recursive conversion/serialization."""
    pending: list[tuple[Any, int]] = [(value, 0)]
    visited = 0
    while pending:
        current, depth = pending.pop()
        visited += 1
        if depth > max_depth:
            raise ValueError("catalog exceeded maximum nesting depth")
        if visited > max_nodes:
            raise ValueError("catalog exceeded maximum node count")
        if isinstance(current, dict):
            if any(not isinstance(key, str) for key in current):
                raise ValueError("catalog object keys must be strings")
            pending.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, (list, tuple)):
            pending.extend((item, depth + 1) for item in current)
        elif isinstance(current, float) and not math.isfinite(current):
            raise ValueError("catalog contains a non-finite number")
        elif current is not None and not isinstance(current, (str, int, float, bool)):
            model_dump = getattr(current, "model_dump", None)
            if callable(model_dump):
                pending.append((model_dump(mode="json", exclude_none=True), depth + 1))
            else:
                raise ValueError("catalog contains an unsupported non-JSON value")


def _validate_catalog_size(value: Any, *, max_bytes: int = 1_048_576) -> None:
    """Reject oversized JSON metadata before passing it to recursive validators."""
    normalized = _catalog_value(value)
    encoded = json.dumps(
        normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    if len(encoded.encode("utf-8")) > max_bytes:
        raise ValueError("catalog exceeded maximum serialized size")


def schema_fingerprint(tools: list[Any]) -> str:
    """Fingerprint every model-visible/dispatch-relevant tool catalog field."""
    bounded_values = [
        {
            "name": tool.name,
            "description": getattr(tool, "description", None),
            "input_schema": tool.input_schema,
            "output_schema": getattr(tool, "output_schema", None),
            "annotations": getattr(tool, "annotations", None),
        }
        for tool in tools
    ]
    _validate_catalog_bounds(bounded_values)
    names = [tool.name for tool in tools]
    if any(not isinstance(name, str) or not name for name in names):
        raise ValueError("catalog tool names must be non-empty strings")
    if len(set(names)) != len(names):
        raise ValueError("catalog contains duplicate tool names")
    catalog = [
        {
            "name": tool.name,
            "description": getattr(tool, "description", None),
            "input_schema": _catalog_value(tool.input_schema),
            "output_schema": _catalog_value(getattr(tool, "output_schema", None)),
            "annotations": _catalog_value(getattr(tool, "annotations", None)),
        }
        for tool in sorted(tools, key=lambda item: item.name)
    ]
    encoded = json.dumps(
        catalog, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    if len(encoded.encode("utf-8")) > 1_048_576:
        raise ValueError("catalog exceeded maximum serialized size")
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


async def list_all_pages(
    client: Any,
    method_name: str,
    items_attribute: str,
    *,
    max_pages: int = 100,
    max_items: int = 10_000,
) -> list[Any]:
    """Drain one MCP list endpoint using opaque cursors and strict resource bounds."""
    if (
        isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1
        or isinstance(max_items, bool) or not isinstance(max_items, int) or max_items < 1
    ):
        raise ValueError("pagination limits must be positive integers")
    method = getattr(client, method_name, None)
    if not callable(method):
        raise ValueError("MCP client does not expose the requested list method")
    cursor: str | None = None
    seen_cursors: set[str] = set()
    collected: list[Any] = []
    for page_number in range(max_pages):
        page = await method(cursor=cursor)
        items = getattr(page, items_attribute, None)
        if not isinstance(items, list):
            raise ValueError("MCP list response has an invalid item collection")
        if len(collected) + len(items) > max_items:
            raise ValueError("MCP catalog exceeded the configured item limit")
        collected.extend(items)
        next_cursor = getattr(page, "next_cursor", None)
        if next_cursor is None:
            return collected
        if not isinstance(next_cursor, str) or not next_cursor:
            raise ValueError("MCP pagination returned an invalid cursor")
        if next_cursor in seen_cursors or next_cursor == cursor:
            raise ValueError("MCP pagination cursor repeated")
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    raise ValueError("MCP pagination exceeded the configured page limit")


async def inspect(args: argparse.Namespace) -> dict[str, Any]:
    server: str | StdioServerParameters
    if args.endpoint:
        server = args.endpoint
    else:
        server = StdioServerParameters(command=args.command, args=args.arg)

    async with asyncio.timeout(validate_timeout(args.timeout)):
        async with Client(server) as client:
            tools = await list_all_pages(client, "list_tools", "tools")
            invalid = validate_catalog_schemas(tools)

            capabilities = client.server_capabilities
            resources = await list_all_pages(client, "list_resources", "resources") if capabilities.resources else []
            prompts = await list_all_pages(client, "list_prompts", "prompts") if capabilities.prompts else []
            resource_templates = await list_all_pages(client, "list_resource_templates", "resource_templates") if capabilities.resources else []
            info = client.server_info
            return {
                "probe": "mcp-sdk-v2-readonly",
                "protocol_version": client.protocol_version,
                "server_name": info.name if info else None,
                "capabilities": {
                    "tools": capabilities.tools is not None,
                    "resources": capabilities.resources is not None,
                    "prompts": capabilities.prompts is not None,
                },
                "counts": {
                    "tools": len(tools),
                    "resources": len(resources),
                    "resource_templates": len(resource_templates),
                    "prompts": len(prompts),
                },
                "tool_schema_fingerprint": schema_fingerprint(tools),
                "catalog_fingerprint": catalog_fingerprint(
                    tools=tools, resources=resources,
                    resource_templates=resource_templates, prompts=prompts,
                    capabilities=[{
                        "tools": capabilities.tools is not None,
                        "resources": capabilities.resources is not None,
                        "prompts": capabilities.prompts is not None,
                    }],
                ),
                "invalid_tool_schemas": invalid,
            }


def catalog_fingerprint(
    *,
    tools: list[Any],
    resources: list[Any],
    resource_templates: list[Any],
    prompts: list[Any],
    capabilities: list[Any] | None = None,
) -> str:
    """Fingerprint the complete discovered catalog, not only callable tools.

    Tool-only fingerprints remain the approval binding. This broader digest is
    for cache invalidation when resources, templates, prompts, or capabilities
    change without changing the callable tool set.
    """
    catalog = {
        "tools": tools,
        "resources": resources,
        "resource_templates": resource_templates,
        "prompts": prompts,
        "capabilities": capabilities or [],
    }
    normalized: dict[str, list[Any]] = {}
    for kind, entries in catalog.items():
        if not isinstance(entries, list):
            raise ValueError("catalog collections must be lists")
        values = [_catalog_value(entry) for entry in entries]
        # Sorting by canonical JSON makes ordering irrelevant while preserving
        # duplicate entries: duplicates are still meaningful server output.
        normalized[kind] = sorted(
            values,
            key=lambda item: json.dumps(
                item, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False,
            ),
        )
    _validate_catalog_bounds(normalized)
    encoded = json.dumps(
        normalized, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )
    if len(encoded.encode("utf-8")) > 1_048_576:
        raise ValueError("catalog exceeded maximum serialized size")
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    transport = parser.add_mutually_exclusive_group(required=True)
    transport.add_argument("--endpoint", help="MCP Streamable HTTP endpoint")
    transport.add_argument("--command", help="Local stdio server executable")
    parser.add_argument("--arg", action="append", default=[], help="stdio argument (repeatable)")
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args()
    try:
        args.timeout = validate_timeout(args.timeout)
    except ValueError as exc:
        parser.error(str(exc))
    return args


def main() -> int:
    args = parse_args()
    try:
        result = asyncio.run(inspect(args))
    except TimeoutError:
        print(json.dumps({"error": "probe_timeout"}))
        return 3
    except Exception as exc:
        # Exception messages may contain endpoint or transport details; emit only the type.
        print(json.dumps({"error": type(exc).__name__}))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 4 if result["invalid_tool_schemas"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
