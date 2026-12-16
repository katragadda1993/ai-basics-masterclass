"""Official MCP Python SDK adapter for stdio and Streamable HTTP.

The adapter owns a single connection lifecycle. Callers must use it as an
async context manager; reconnecting means opening a fresh instance.
"""
from __future__ import annotations

import asyncio
import ipaddress
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from mcp import Client, StdioServerParameters


# Direct adapter callers must receive the same environment restrictions as registry users.
_DANGEROUS_ENV_KEYS = frozenset({
    "BASH_ENV", "ENV", "GCONV_PATH", "IFS", "LD_PRELOAD",
    "LD_LIBRARY_PATH", "LD_AUDIT", "NODE_OPTIONS", "NODE_PATH",
    "PERL5OPT", "PERL5LIB", "PYTHONHOME", "PYTHONPATH", "RUBYOPT",
    "RUBYLIB", "SHELLOPTS", "CDPATH",
})
_MAX_ENV_VARS = 64
_MAX_ENV_VALUE_BYTES = 16_384
_MAX_ENV_TOTAL_BYTES = 65_536
_MAX_STDIO_ARGS = 128
_MAX_STDIO_ARGS_BYTES = 32_768


@dataclass(frozen=True, slots=True)
class MCPServerConfig:
    server_id: str
    transport: Literal["stdio", "streamable_http"]
    command: str | None = None
    args: tuple[str, ...] = ()
    cwd: str | None = None
    workspace_root: str | None = None
    env: dict[str, str] = field(default_factory=dict)
    endpoint: str | None = None


def _validate_env(env: dict[str, str]) -> None:
    if not isinstance(env, dict):
        raise ValueError("MCP environment must be a dictionary of string keys and values")
    if len(env) > _MAX_ENV_VARS:
        raise ValueError(f"MCP environment exceeds the {_MAX_ENV_VARS} variable limit")

    total_bytes = 0
    for key, value in env.items():
        if not isinstance(key, str):
            raise ValueError("MCP environment variable names must be strings")
        valid_name = (
            bool(key)
            and key[0].isascii()
            and (key[0].isalpha() or key[0] == "_")
            and all(char.isascii() and (char.isalnum() or char == "_") for char in key)
        )
        if not valid_name:
            raise ValueError(f"Invalid environment variable name: {key!r}")
        if key.upper() in _DANGEROUS_ENV_KEYS or key.upper().startswith(("DYLD_", "LD_")):
            raise ValueError(f"Environment variable {key!r} can alter child-process runtime loading and is not permitted")
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError(f"Invalid environment variable value for {key!r}")
        value_bytes = len(value.encode("utf-8"))
        if value_bytes > _MAX_ENV_VALUE_BYTES:
            raise ValueError(f"Environment variable {key!r} exceeds the {_MAX_ENV_VALUE_BYTES}-byte value limit")
        total_bytes += len(key) + value_bytes
        if total_bytes > _MAX_ENV_TOTAL_BYTES:
            raise ValueError(f"MCP environment exceeds the {_MAX_ENV_TOTAL_BYTES}-byte aggregate limit")


def _validate_http_endpoint(endpoint: str, allowed_hosts: frozenset[str]) -> None:
    if any(char.isspace() or ord(char) < 0x20 for char in endpoint):
        raise ValueError("MCP endpoint must not contain whitespace or control characters")
    parsed = urlsplit(endpoint)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("MCP endpoint must be an absolute HTTP(S) URL")
    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Credentials and fragments are not allowed in MCP endpoint URLs")
    if parsed.query:
        raise ValueError("MCP endpoint query strings are not allowed; configure headers separately")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("MCP endpoint port must be an integer from 1 to 65535") from exc
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("MCP endpoint port must be between 1 and 65535")
    host = parsed.hostname.lower().rstrip(".")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if parsed.scheme == "http" and (address is None or not address.is_loopback):
        raise ValueError("Plain HTTP is permitted only for loopback MCP servers")
    if address is not None and not (address.is_global or address.is_loopback):
        raise ValueError("Non-public IP endpoints are not permitted")
    if host not in allowed_hosts and not (address is not None and address.is_loopback):
        raise ValueError("MCP endpoint host is not in the configured allowlist")


class MCPConnection:
    """Connected official-SDK client exposing bounded, paginated operations."""

    def __init__(self, config: MCPServerConfig, *, allowed_commands: frozenset[str] = frozenset(), allowed_http_hosts: frozenset[str] = frozenset(), timeout_seconds: float = 30.0, max_pages: int = 100, max_items: int = 10_000) -> None:
        if not config.server_id or len(config.server_id) > 200:
            raise ValueError("Invalid MCP server id")
        if not 1 <= timeout_seconds <= 600:
            raise ValueError("timeout_seconds must be between 1 and 600")
        if not 1 <= max_pages <= 1000:
            raise ValueError("max_pages must be between 1 and 1000")
        if not 1 <= max_items <= 100_000:
            raise ValueError("max_items must be between 1 and 100000")
        self.config = config
        self.timeout_seconds = timeout_seconds
        self.max_pages = max_pages
        self.max_items = max_items
        self._client: Client | None = None
        if config.transport == "stdio":
            if not config.command or not Path(config.command).is_absolute():
                raise ValueError("stdio command must be an absolute executable path")
            command_path = Path(config.command).resolve(strict=True)
            if not command_path.is_file() or not os.access(command_path, os.X_OK):
                raise ValueError("stdio command must resolve to an executable regular file")
            command = str(command_path)
            allowed = {str(Path(item).resolve(strict=True)) for item in allowed_commands}
            if command not in allowed:
                raise ValueError("stdio executable is not in the configured command allowlist")
            if config.cwd is None or config.workspace_root is None:
                raise ValueError("stdio working directory and workspace root are required")
            root = Path(config.workspace_root).resolve(strict=True)
            cwd = Path(config.cwd).resolve(strict=True)
            if not root.is_dir() or not cwd.is_dir() or not cwd.is_relative_to(root):
                raise ValueError("stdio working directory must remain inside the workspace root")
            _validate_env(config.env)
            if not isinstance(config.args, tuple):
                raise ValueError("stdio arguments must be an immutable tuple")
            if len(config.args) > _MAX_STDIO_ARGS:
                raise ValueError(f"stdio arguments exceed the {_MAX_STDIO_ARGS}-argument limit")
            if any(not isinstance(arg, str) or any(char in arg for char in ("\\x00", "\\n", "\\r")) for arg in config.args):
                raise ValueError("stdio arguments must be strings without NUL bytes or line breaks")
            if sum(len(arg.encode("utf-8")) for arg in config.args) > _MAX_STDIO_ARGS_BYTES:
                raise ValueError("Combined stdio arguments exceed the 32 KiB safety limit")
            self._target = StdioServerParameters(command=command, args=list(config.args), env=dict(config.env), cwd=str(cwd))
        elif config.transport == "streamable_http":
            if not config.endpoint:
                raise ValueError("Streamable HTTP endpoint is required")
            _validate_http_endpoint(config.endpoint, allowed_http_hosts)
            self._target = config.endpoint
        else:
            raise ValueError("Unsupported MCP transport")

    async def __aenter__(self) -> "MCPConnection":
        self._client = Client(self._target)
        try:
            await self._client.__aenter__()
        except BaseException:
            self._client = None
            raise
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        # Retain the SDK client until shutdown succeeds. If transport cleanup
        # fails, callers can retry __aexit__ on this same connection object.
        client = self._client
        if client is not None:
            await client.__aexit__(exc_type, exc, tb)
            self._client = None

    def _connected(self) -> Client:
        if self._client is None:
            raise RuntimeError("MCP connection is not open; use the async context manager")
        return self._client

    async def _list_all(self, method_name: str) -> list[Any]:
        client = self._connected()
        method = getattr(client, method_name)
        cursor: str | None = None
        items: list[Any] = []
        seen_cursors: set[str] = set()
        item_attribute = {"list_tools": "tools", "list_resources": "resources", "list_resource_templates": "resource_templates", "list_prompts": "prompts"}[method_name]
        # A listing is one logical operation: pagination must share one deadline.
        # Per-page timeouts let a slow server multiply the caller's wait by max_pages.
        async with asyncio.timeout(self.timeout_seconds):
            for _ in range(self.max_pages):
                result = await method(cursor=cursor)
                page_items = getattr(result, item_attribute)
                if len(page_items) > self.max_items - len(items):
                    raise RuntimeError(f"MCP listing exceeded the {self.max_items} item limit")
                items.extend(page_items)
                cursor = result.next_cursor
                if cursor is None:
                    return items
                if cursor in seen_cursors:
                    raise RuntimeError("MCP server repeated a pagination cursor")
                seen_cursors.add(cursor)
        raise RuntimeError(f"MCP pagination exceeded {self.max_pages} pages")

    async def list_tools(self) -> list[dict[str, Any]]:
        result = []
        for tool in await self._list_all("list_tools"):
            schema = getattr(tool, "input_schema", None)
            if schema is None:
                schema = getattr(tool, "inputSchema", None)
            result.append({"name": tool.name, "description": getattr(tool, "description", None) or "", "inputSchema": schema})
        return result

    async def list_resources(self) -> list[Any]:
        return await self._list_all("list_resources")

    async def list_resource_templates(self) -> list[Any]:
        return await self._list_all("list_resource_templates")

    async def list_prompts(self) -> list[Any]:
        return await self._list_all("list_prompts")

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        result = await asyncio.wait_for(self._connected().call_tool(name, arguments), timeout=self.timeout_seconds)
        return result.model_dump(mode="json", by_alias=True, exclude_none=True)
