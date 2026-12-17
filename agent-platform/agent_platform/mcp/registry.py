from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Callable

from .catalog import CatalogCache
from .sdk_client import MCPConnection, MCPServerConfig


class ServerState(StrEnum):
    DISABLED = "disabled"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    FAILED = "failed"


@dataclass(slots=True)
class _Entry:
    config: MCPServerConfig
    enabled: bool
    risk_overrides: dict[str, str]
    state: ServerState = ServerState.DISCONNECTED
    connection: Any = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class MCPServerRegistry:
    """In-process lifecycle manager; configuration persistence belongs to the application layer.

    The factory is injectable so tests and alternative transports can use the same
    lifecycle contract. A registry never infers permissions from server annotations.
    """

    def __init__(
        self,
        catalog: CatalogCache,
        *,
        connection_factory: Callable[[MCPServerConfig], Any] | None = None,
    ) -> None:
        self.catalog = catalog
        self._factory = connection_factory or (
            lambda config: MCPConnection(config, allowed_commands=frozenset({config.command}))
        )
        self._entries: dict[str, _Entry] = {}
        self._registry_lock = asyncio.Lock()

    async def register(
        self,
        config: MCPServerConfig,
        *,
        enabled: bool = True,
        risk_overrides: dict[str, str] | None = None,
    ) -> None:
        async with self._registry_lock:
            if config.server_id in self._entries:
                raise ValueError("MCP server ID is already registered")
            overrides = dict(risk_overrides or {})
            if any(value not in {"read", "write", "consequential"} for value in overrides.values()):
                raise ValueError("invalid operator risk classification")
            self._entries[config.server_id] = _Entry(
                config=config,
                enabled=enabled,
                risk_overrides=overrides,
                state=ServerState.DISCONNECTED if enabled else ServerState.DISABLED,
            )

    async def connect(self, server_id: str) -> list[Any]:
        entry = self._entry(server_id)
        async with entry.lock:
            if not entry.enabled:
                raise RuntimeError("MCP server is disabled")
            if entry.state is ServerState.CONNECTED:
                return self.catalog.get(server_id)
            entry.state = ServerState.CONNECTING
            manager = self._factory(entry.config)
            try:
                connection = await manager.__aenter__()
                tools = await connection.list_tools()
                self.catalog.update(
                    server_id, tools, risk_overrides=entry.risk_overrides
                )
            except BaseException:
                try:
                    await manager.__aexit__(None, None, None)
                finally:
                    entry.connection = None
                    entry.state = ServerState.FAILED
                raise
            entry.connection = manager
            entry.state = ServerState.CONNECTED
            return tools

    async def disconnect(self, server_id: str) -> None:
        entry = self._entry(server_id)
        async with entry.lock:
            manager = entry.connection
            entry.connection = None
            if manager is not None:
                try:
                    await manager.__aexit__(None, None, None)
                finally:
                    entry.state = ServerState.DISCONNECTED if entry.enabled else ServerState.DISABLED
            else:
                entry.state = ServerState.DISCONNECTED if entry.enabled else ServerState.DISABLED

    async def set_enabled(self, server_id: str, enabled: bool) -> None:
        entry = self._entry(server_id)
        async with entry.lock:
            if not enabled and entry.connection is not None:
                manager = entry.connection
                entry.connection = None
                try:
                    await manager.__aexit__(None, None, None)
                finally:
                    entry.enabled = False
                    entry.state = ServerState.DISABLED
                return
            entry.enabled = enabled
            entry.state = ServerState.DISCONNECTED if enabled else ServerState.DISABLED

    async def status(self, server_id: str) -> ServerState:
        entry = self._entry(server_id)
        async with entry.lock:
            return entry.state

    async def close(self) -> None:
        for server_id in tuple(self._entries):
            await self.disconnect(server_id)

    def _entry(self, server_id: str) -> _Entry:
        try:
            return self._entries[server_id]
        except KeyError as exc:
            raise KeyError(f"unknown MCP server: {server_id}") from exc
