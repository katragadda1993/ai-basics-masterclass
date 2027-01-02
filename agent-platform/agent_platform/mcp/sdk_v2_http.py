from __future__ import annotations

import asyncio
import ipaddress
import json
import math
from contextlib import AsyncExitStack
from typing import Any, Callable
from urllib.parse import urlsplit

class MCPv2HTTPConnection:
    """MCP SDK v2 Streamable HTTP adapter with explicit endpoint allowlisting.

    The SDK owns protocol negotiation and HTTP transport details. This adapter
    only exposes bounded discovery and invocation; authorization, argument
    schema validation, approvals and audit remain in the host invocation gate.
    """

    def __init__(
        self,
        server_id: str,
        endpoint: str,
        *,
        allowed_hosts: frozenset[str],
        timeout_seconds: float = 15,
        max_tool_pages: int = 100,
        max_tools: int = 5000,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        if not isinstance(server_id, str) or not server_id or len(server_id) > 128:
            raise ValueError("invalid MCP server ID")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0
                or timeout_seconds > 300):
            raise ValueError("timeout must be a finite number in (0, 300]")
        if (isinstance(max_tool_pages, bool) or not isinstance(max_tool_pages, int)
                or not 1 <= max_tool_pages <= 1000):
            raise ValueError("max_tool_pages must be an integer in [1, 1000]")
        if (isinstance(max_tools, bool) or not isinstance(max_tools, int)
                or not 1 <= max_tools <= 100000):
            raise ValueError("max_tools must be an integer in [1, 100000]")
        parsed = urlsplit(endpoint)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.fragment or parsed.query):
            raise ValueError("MCP endpoint must be an HTTP(S) URL without credentials, query or fragment")
        host = parsed.hostname.rstrip(".").lower()
        if host not in {item.rstrip(".").lower() for item in allowed_hosts}:
            raise ValueError("MCP endpoint host is not allowlisted")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (address.is_loopback or address.is_link_local
                                    or address.is_private or address.is_reserved):
            if host not in {item.rstrip(".").lower() for item in allowed_hosts}:
                raise ValueError("private MCP endpoint is not explicitly allowlisted")
        self.server_id = server_id
        self.endpoint = endpoint
        self.timeout_seconds = float(timeout_seconds)
        self.max_tool_pages = max_tool_pages
        self.max_tools = max_tools
        self._client_factory = client_factory
        self._stack: AsyncExitStack | None = None
        self._client: Any = None

    async def __aenter__(self) -> "MCPv2HTTPConnection":
        if self._client is not None:
            raise RuntimeError("MCP connection is already open")
        factory = self._client_factory
        if factory is None:
            try:
                from mcp import Client
            except ImportError as exc:
                raise RuntimeError("MCP SDK v2 is required; install mcp==2.4.1") from exc
            factory = Client
        stack = AsyncExitStack()
        await stack.__aenter__()
        try:
            self._client = await asyncio.wait_for(
                stack.enter_async_context(factory(self.endpoint)),
                timeout=self.timeout_seconds,
            )
        except BaseException:
            await stack.__aexit__(None, None, None)
            raise
        self._stack = stack
        return self

    async def __aexit__(self, *exc: Any) -> None:
        stack, self._stack = self._stack, None
        self._client = None
        if stack is not None:
            await stack.__aexit__(*exc)

    @property
    def protocol_version(self) -> str:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        return self._client.protocol_version

    @property
    def server_info(self) -> Any:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        return self._client.server_info

    @property
    def server_capabilities(self) -> Any:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        return self._client.server_capabilities

    async def list_tools(self) -> list[dict[str, Any]]:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        tools: list[dict[str, Any]] = []
        cursor: str | None = None
        seen: set[str] = set()
        for _ in range(self.max_tool_pages):
            result = await asyncio.wait_for(
                self._client.list_tools(cursor=cursor), timeout=self.timeout_seconds
            )
            for tool in result.tools:
                if len(tools) >= self.max_tools:
                    raise RuntimeError("MCP tool catalog exceeds configured maximum")
                tools.append({
                    "name": tool.name,
                    "description": tool.description or "",
                    "inputSchema": tool.input_schema,
                    **({"outputSchema": tool.output_schema} if tool.output_schema else {}),
                })
            next_cursor = result.next_cursor
            if next_cursor is None:
                return tools
            if not isinstance(next_cursor, str) or not next_cursor:
                raise RuntimeError("MCP server returned an invalid pagination cursor")
            if next_cursor == cursor or next_cursor in seen:
                raise RuntimeError("MCP server returned a repeated pagination cursor")
            seen.add(next_cursor)
            cursor = next_cursor
        raise RuntimeError("MCP tool discovery exceeded configured page limit")

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        if not isinstance(name, str) or not name.strip() or len(name) > 256:
            raise ValueError("invalid MCP tool name")
        if not isinstance(arguments, dict):
            raise ValueError("MCP tool arguments must be a JSON object")
        try:
            encoded = json.dumps(
                arguments, ensure_ascii=False, separators=(",", ":"), allow_nan=False
            ).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("MCP tool arguments must be finite, acyclic JSON data") from exc
        if len(encoded) > 1_048_576:
            raise ValueError("MCP tool arguments exceed the 1 MiB request limit")
        return await asyncio.wait_for(
            self._client.call_tool(name, arguments), timeout=self.timeout_seconds
        )
