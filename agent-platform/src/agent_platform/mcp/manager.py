"""Explicit MCP connection lifecycle manager.

Configuration never starts a process by itself. Operators call start() after
reviewing the server entry; the manager resolves secret references only at the
connection boundary and never returns resolved values in status responses.
"""
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig
from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig as SDKConfig


@dataclass(frozen=True, slots=True)
class ServerStatus:
    name: str
    state: str
    tools: int = 0
    resources: int = 0
    prompts: int = 0
    error: str | None = None


class MCPManager:
    """Owns live MCP connections; grants remain enforced by MCPHost."""

    def __init__(
        self,
        registry: MCPRegistry,
        *,
        workspace_root: Path,
        allowed_commands: frozenset[str] = frozenset(),
        allowed_http_hosts: frozenset[str] = frozenset(),
        connection_factory: Callable[..., Any] = MCPConnection,
    ) -> None:
        self.registry = registry
        self.workspace_root = workspace_root.resolve(strict=True)
        self.allowed_commands = allowed_commands
        self.allowed_http_hosts = allowed_http_hosts
        self.connection_factory = connection_factory
        self._connections: dict[str, Any] = {}
        self._status: dict[str, ServerStatus] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()

    async def _lock_for(self, name: str) -> asyncio.Lock:
        async with self._guard:
            return self._locks.setdefault(name.casefold(), asyncio.Lock())

    def _config(self, entry: MCPServerConfig) -> SDKConfig:
        # Secret values are resolved at the last responsible moment and are
        # never persisted in registry configuration or exposed by status().
        resolved_env: dict[str, str] = {}
        for key, reference in entry.env_refs.items():
            value = os.environ.get(reference)
            if value is None:
                raise ValueError(f"Required environment reference {reference!r} is not set")
            resolved_env[key] = value

        return SDKConfig(
            server_id=entry.name,
            transport=entry.transport,
            command=entry.command,
            args=entry.args,
            cwd=str(self.workspace_root),
            workspace_root=str(self.workspace_root),
            env=resolved_env,
            endpoint=entry.endpoint,
        )

    async def start(self, name: str) -> ServerStatus:
        lock = await self._lock_for(name)
        async with lock:
            key = name.casefold()
            if key in self._connections:
                return self._status[key]
            entry = next((item for item in self.registry.list()
                          if item.name.casefold() == key), None)
            if entry is None:
                raise KeyError(f"Unknown MCP server: {name}")
            if not entry.enabled:
                raise PermissionError("MCP server is disabled in the registry")
            self._status[key] = ServerStatus(entry.name, "starting")
            connection = None
            try:
                connection = self.connection_factory(
                    self._config(entry),
                    allowed_commands=self.allowed_commands,
                    allowed_http_hosts=self.allowed_http_hosts,
                )
                await connection.__aenter__()
                tools, resources, prompts = await asyncio.gather(
                    connection.list_tools(),
                    connection.list_resources(),
                    connection.list_prompts(),
                )
                self._connections[key] = connection
                status = ServerStatus(entry.name, "connected", len(tools),
                                      len(resources), len(prompts))
                self._status[key] = status
                return status
            except Exception as exc:
                if connection is not None:
                    try:
                        await connection.__aexit__(type(exc), exc, exc.__traceback__)
                    except Exception:
                        pass
                # Exception text from an untrusted server can contain secrets.
                self._status[key] = ServerStatus(entry.name, "error",
                                                  error=type(exc).__name__)
                raise

    async def stop(self, name: str) -> ServerStatus:
        lock = await self._lock_for(name)
        async with lock:
            key = name.casefold()
            connection = self._connections.pop(key, None)
            current = self._status.get(key, ServerStatus(name, "stopped"))
            if connection is not None:
                await connection.__aexit__(None, None, None)
            stopped = ServerStatus(current.name, "stopped")
            self._status[key] = stopped
            return stopped

    def status(self) -> list[ServerStatus]:
        return sorted(self._status.values(), key=lambda item: item.name.casefold())

    async def close(self) -> None:
        # Stop all connections even if one server fails to shut down cleanly.
        results = await asyncio.gather(
            *(self.stop(status.name) for status in self.status()
              if status.state in {"connected", "error", "starting"}),
            return_exceptions=True,
        )
        failures = [item for item in results if isinstance(item, BaseException)]
        if failures:
            raise RuntimeError(f"{len(failures)} MCP connection(s) failed to close")
