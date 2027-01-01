from __future__ import annotations

import asyncio
import json
import math
import re
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Callable

from .sdk_client import MCPServerConfig


class MCPv2StdioConnection:
    """Official MCP Python SDK v2 stdio adapter.

    The SDK owns protocol negotiation and subprocess cleanup. This adapter keeps
    the platform's existing transport-neutral interface and never inherits the
    host environment: only explicitly supplied per-server variables are passed.
    Authorization, schema validation and approval remain in MCPInvocationGate.
    """

    def __init__(
        self,
        config: MCPServerConfig,
        *,
        allowed_commands: frozenset[str],
        timeout_seconds: float = 15,
        max_tool_pages: int = 100,
        max_tools: int = 5000,
        extra_env: dict[str, str] | None = None,
        client_factory: Callable[..., Any] | None = None,
        params_factory: Callable[..., Any] | None = None,
    ) -> None:
        if config.transport != "stdio":
            raise ValueError("only stdio is supported by this adapter")
        if not config.server_id or len(config.server_id) > 128:
            raise ValueError("invalid MCP server ID")
        if config.command not in allowed_commands:
            raise ValueError("MCP command is not allowlisted")
        if not isinstance(config.args, tuple) or len(config.args) > 128:
            raise ValueError("args must be a tuple of at most 128 items")
        if any(not isinstance(arg, str) or "\x00" in arg or len(arg) > 4096 for arg in config.args):
            raise ValueError("invalid MCP process argument")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0
                or timeout_seconds > 300):
            raise ValueError("timeout must be a finite number in (0, 300]")
        if (isinstance(max_tool_pages, bool) or not isinstance(max_tool_pages, int)
                or max_tool_pages < 1 or max_tool_pages > 1000):
            raise ValueError("max_tool_pages must be an integer in [1, 1000]")
        if (isinstance(max_tools, bool) or not isinstance(max_tools, int)
                or max_tools < 1 or max_tools > 100000):
            raise ValueError("max_tools must be an integer in [1, 100000]")
        if extra_env is not None:
            if not isinstance(extra_env, dict) or len(extra_env) > 64:
                raise ValueError("explicit MCP environment must contain at most 64 entries")
            total_env_bytes = 0
            for key, value in extra_env.items():
                if (
                    not isinstance(key, str)
                    or not isinstance(value, str)
                    or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", key)
                    or "\x00" in value
                    or len(value.encode("utf-8")) > 8192
                ):
                    raise ValueError("invalid explicit MCP environment entry")
                total_env_bytes += len(key.encode("utf-8")) + len(value.encode("utf-8"))
            if total_env_bytes > 65536:
                raise ValueError("explicit MCP environment exceeds the 64 KiB limit")
        self.config = config
        self.timeout_seconds = timeout_seconds
        self.max_tool_pages = max_tool_pages
        self.max_tools = max_tools
        self.extra_env = dict(extra_env or {})
        self._client_factory = client_factory
        self._params_factory = params_factory
        self._stack: AsyncExitStack | None = None
        self._client: Any = None

    def _working_directory(self) -> str | None:
        root = Path(self.config.workspace_root).resolve() if self.config.workspace_root else None
        cwd = Path(self.config.cwd).resolve() if self.config.cwd else root
        if root is not None and cwd is not None:
            try:
                cwd.relative_to(root)
            except ValueError as exc:
                raise ValueError("MCP working directory escapes configured workspace") from exc
        return str(cwd) if cwd is not None else None

    async def __aenter__(self) -> MCPv2StdioConnection:
        if self._client is not None:
            raise RuntimeError("MCP connection is already open")
        if self._client_factory is None or self._params_factory is None:
            try:
                from mcp import Client, StdioServerParameters
            except ImportError as exc:
                raise RuntimeError(
                    "MCP SDK v2 is required for MCPv2StdioConnection; install mcp==2.4.1"
                ) from exc
            client_factory = Client
            params_factory = StdioServerParameters
        else:
            client_factory = self._client_factory
            params_factory = self._params_factory

        params = params_factory(
            command=self.config.command,
            args=list(self.config.args),
            cwd=self._working_directory(),
            env=self.extra_env or None,
            encoding_error_handler="strict",
        )
        stack = AsyncExitStack()
        await stack.__aenter__()
        try:
            client = client_factory(params, read_timeout_seconds=self.timeout_seconds)
            self._client = await asyncio.wait_for(
                stack.enter_async_context(client), timeout=self.timeout_seconds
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
        """Negotiated MCP protocol version (SDK-owned public metadata)."""
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        return self._client.protocol_version

    @property
    def server_info(self) -> Any:
        """Server identity when supplied by the remote MCP server."""
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        return self._client.server_info

    @property
    def server_capabilities(self) -> Any:
        """Capabilities negotiated for this connection."""
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        return self._client.server_capabilities

    async def list_tools(self) -> list[dict[str, Any]]:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        tools: list[dict[str, Any]] = []
        cursor: str | None = None
        seen_cursors: set[str] = set()
        for _page_number in range(self.max_tool_pages):
            result = await asyncio.wait_for(
                self._client.list_tools(cursor=cursor),
                timeout=self.timeout_seconds,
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
            if next_cursor in seen_cursors or next_cursor == cursor:
                raise RuntimeError("MCP server returned a repeated pagination cursor")
            seen_cursors.add(next_cursor)
            cursor = next_cursor
        raise RuntimeError("MCP tool discovery exceeded configured page limit")

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        if self._client is None:
            raise RuntimeError("MCP connection is not open")
        if not isinstance(name, str) or not name.strip() or len(name) > 256:
            raise ValueError("MCP tool name must be a non-empty string of at most 256 characters")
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
            self._client.call_tool(name, arguments),
            timeout=self.timeout_seconds,
        )
