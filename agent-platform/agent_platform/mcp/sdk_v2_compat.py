"""Isolated adapter for the official MCP Python SDK v2 client API.

The production adapter remains on SDK v1 until its transport, auth, and lifecycle
contracts are migrated. This module is intentionally import-lazy so v1 installs
can import the package without installing SDK v2.
"""
from __future__ import annotations

import asyncio
import json
import math
from collections.abc import Mapping
from typing import Any, Callable


class MCPV2ClientConnection:
    """Small v2 Client adapter matching the registry connection protocol.

    target is a v2 Client target: a URL, StdioServerParameters, an in-process
    MCP server, or a custom async transport. Command allowlisting and workspace
    policy must be enforced before constructing this adapter.
    """

    def __init__(
        self,
        target: Any,
        *,
        client_factory: Callable[..., Any] | None = None,
        timeout_seconds: float = 15,
        max_pages: int = 100,
    ) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
            or timeout_seconds > 300
        ):
            raise ValueError("timeout_seconds must be finite and in (0, 300]")
        if isinstance(max_pages, bool) or not isinstance(max_pages, int) or not 1 <= max_pages <= 1000:
            raise ValueError("max_pages must be an integer in [1, 1000]")
        self._target = target
        self._client_factory = client_factory
        self._timeout = float(timeout_seconds)
        self._max_pages = max_pages
        self._client: Any = None

    async def __aenter__(self) -> MCPV2ClientConnection:
        if self._client is not None:
            raise RuntimeError("MCP v2 connection is already open")
        factory = self._client_factory
        if factory is None:
            try:
                from mcp import Client
            except ImportError as exc:
                raise RuntimeError(
                    "MCP SDK v2 is not installed; install mcp>=2,<3 to use this adapter"
                ) from exc
            factory = Client
        client = factory(self._target, read_timeout_seconds=self._timeout)
        await client.__aenter__()
        self._client = client
        return self

    async def __aexit__(self, *exc: Any) -> None:
        client, self._client = self._client, None
        if client is not None:
            await client.__aexit__(*exc)

    async def list_tools(self) -> list[Any]:
        if self._client is None:
            raise RuntimeError("MCP v2 connection is not open")
        tools: list[Any] = []
        cursor: str | None = None
        seen_cursors: set[str] = set()
        page_count = 0
        while True:
            if cursor is not None:
                if not isinstance(cursor, str) or not cursor:
                    raise RuntimeError("MCP v2 tools/list returned an invalid pagination cursor")
                if cursor in seen_cursors:
                    raise RuntimeError("MCP v2 tools/list repeated a pagination cursor")
                seen_cursors.add(cursor)
            page = await self._client.list_tools(cursor=cursor)
            page_tools = getattr(page, "tools", None)
            if not isinstance(page_tools, list):
                raise RuntimeError("MCP v2 tools/list returned a malformed page: tools must be a list")
            tools.extend(page_tools)
            page_count += 1
            next_cursor = getattr(page, "next_cursor", None)
            if next_cursor is not None and (not isinstance(next_cursor, str) or not next_cursor):
                raise RuntimeError("MCP v2 tools/list returned an invalid pagination cursor")
            cursor = next_cursor
            if cursor is None:
                return tools
            if page_count >= self._max_pages:
                raise RuntimeError("MCP v2 tools/list exceeded the configured page limit")

    @staticmethod
    def _validate_arguments(arguments: Mapping[str, Any]) -> dict[str, Any]:
        """Bound model-controlled JSON before handing it to an MCP transport."""
        if not isinstance(arguments, Mapping):
            raise ValueError("tool arguments must be a mapping")
        payload = dict(arguments)
        # Track containers on the active DFS path, not globally: shared acyclic
        # references serialize as duplicated JSON subtrees and are valid.
        stack: list[tuple[Any, int, bool]] = [(payload, 0, False)]
        active: set[int] = set()
        nodes = 0
        while stack:
            value, depth, exiting = stack.pop()
            if exiting:
                active.remove(id(value))
                continue
            nodes += 1
            if nodes > 20_000:
                raise ValueError("tool arguments exceed the 20000-node limit")
            if depth > 64:
                raise ValueError("tool arguments exceed the depth limit of 64")
            if isinstance(value, (dict, list, tuple)):
                identity = id(value)
                if identity in active:
                    raise ValueError("tool arguments contain a cyclic reference")
                active.add(identity)
                stack.append((value, depth, True))
                if isinstance(value, dict):
                    for key, child in reversed(list(value.items())):
                        if not isinstance(key, str):
                            raise ValueError("tool argument object keys must be strings")
                        stack.append((child, depth + 1, False))
                else:
                    stack.extend((child, depth + 1, False) for child in reversed(value))
            elif isinstance(value, float) and not math.isfinite(value):
                raise ValueError("tool arguments contain a non-finite number")
            elif value is None or isinstance(value, (str, int, float, bool)):
                continue
            else:
                raise ValueError("tool arguments must contain JSON-compatible values")
        try:
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("tool arguments are not valid JSON") from exc
        if len(encoded.encode("utf-8")) > 256 * 1024:
            raise ValueError("tool arguments exceed the 256 KiB limit")
        return payload

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        if self._client is None:
            raise RuntimeError("MCP v2 connection is not open")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("tool name must be a non-empty string")
        payload = self._validate_arguments(arguments)
        # Enforce the deadline in the host as well as passing it to the SDK.
        # A custom/fake transport may ignore read_timeout_seconds; the host must
        # still bound execution and propagate cancellation to the transport.
        async with asyncio.timeout(self._timeout):
            return await self._client.call_tool(
                name, payload, read_timeout_seconds=self._timeout
            )
