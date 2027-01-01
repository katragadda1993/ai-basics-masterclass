from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from .catalog import CatalogCache
from .connection_protocol import MCPConnectionFactoryProtocol, MCPConnectionManagerProtocol, MCPConnectionProtocol
from .sdk_client import MCPServerConfig
from .http_client import MCPHTTPServerConfig
from .stateless_http import StatelessHTTPConfig

# The registry owns lifecycle for all configured transports. The application-
# supplied factory remains responsible for selecting a policy-enforcing manager.
MCPServerConfigLike = MCPServerConfig | MCPHTTPServerConfig | StatelessHTTPConfig


class ServerState(StrEnum):
    DISABLED = "disabled"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    FAILED = "failed"


@dataclass(slots=True)
class _Entry:
    config: MCPServerConfigLike
    enabled: bool
    risk_overrides: dict[str, str]
    state: ServerState = ServerState.DISCONNECTED
    connection: MCPConnectionManagerProtocol | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class MCPServerRegistry:
    """In-process lifecycle manager; configuration persistence belongs to the application layer.

    The connection factory is mandatory: the application must supply its explicit
    executable allowlist and transport policy. Server annotations never grant access.
    """

    def __init__(
        self,
        catalog: CatalogCache,
        *,
        connection_factory: MCPConnectionFactoryProtocol,
    ) -> None:
        if connection_factory is None:
            raise ValueError("an explicit policy-enforcing connection_factory is required")
        self.catalog = catalog
        self._factory = connection_factory
        self._entries: dict[str, _Entry] = {}
        self._registry_lock = asyncio.Lock()
        self._closing = False

    async def register(
        self,
        config: MCPServerConfigLike,
        *,
        enabled: bool = True,
        risk_overrides: dict[str, str] | None = None,
    ) -> None:
        async with self._registry_lock:
            if self._closing:
                raise RuntimeError("MCP server registry is shutting down")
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
            if self._closing:
                raise RuntimeError("MCP server registry is shutting down")
            if not entry.enabled:
                raise RuntimeError("MCP server is disabled")
            if entry.state is ServerState.CONNECTED:
                return self.catalog.get(server_id)

            entry.state = ServerState.CONNECTING
            manager: MCPConnectionManagerProtocol | None = None
            entered = False
            try:
                manager = self._factory(entry.config)
                connection: MCPConnectionProtocol = await manager.__aenter__()
                entered = True
                negotiate = getattr(connection, "negotiate_protocol", None)
                if callable(negotiate):
                    selected_version = await negotiate()
                    if not isinstance(selected_version, str) or not selected_version:
                        raise RuntimeError("MCP protocol negotiation returned no version")
                tools = await connection.list_tools()
                self.catalog.update(server_id, tools, risk_overrides=entry.risk_overrides)
            except BaseException as original:
                if entered and manager is not None:
                    try:
                        await manager.__aexit__(
                            type(original), original, original.__traceback__
                        )
                    except BaseException as cleanup_error:
                        original.add_note(
                            f"MCP transport cleanup also failed: {cleanup_error!r}"
                        )
                # A failed discovery must not leave the prior tool catalog
                # available to task selection or approval preparation. Empty
                # replacement advances the catalog generation and invalidates
                # every ticket issued against the old capabilities.
                try:
                    self.catalog.update(server_id, [])
                except Exception as invalidation_error:
                    original.add_note(
                        f"MCP catalog invalidation also failed: {invalidation_error!r}"
                    )
                entry.connection = None
                entry.state = ServerState.FAILED
                raise

            entry.connection = manager
            entry.state = ServerState.CONNECTED
            return tools

    async def reconnect(
        self,
        server_id: str,
        *,
        max_attempts: int = 3,
        base_delay: float = 0.25,
        max_delay: float = 2.0,
        total_timeout_seconds: float = 60.0,
        retryable_errors: tuple[type[Exception], ...] = (
            ConnectionError, TimeoutError, OSError,
        ),
    ) -> list[Any]:
        """Reconnect with bounded backoff for transient transport failures only.

        Protocol/schema/policy errors are not transient and fail immediately.
        Callers may add SDK-specific transport exception types explicitly.
        Tool invocations are never replayed; cancellation propagates immediately.
        """
        if (
            isinstance(max_attempts, bool)
            or not isinstance(max_attempts, int)
            or not 1 <= max_attempts <= 10
        ):
            raise ValueError("max_attempts must be an integer between 1 and 10")
        if (
            isinstance(base_delay, bool) or not isinstance(base_delay, (int, float))
            or isinstance(max_delay, bool) or not isinstance(max_delay, (int, float))
            or not math.isfinite(base_delay) or not math.isfinite(max_delay)
            or base_delay < 0 or max_delay < base_delay or max_delay > 30
        ):
            raise ValueError("reconnect delays must be non-negative, max_delay >= base_delay, and max_delay <= 30 seconds")
        if (
            isinstance(total_timeout_seconds, bool)
            or not isinstance(total_timeout_seconds, (int, float))
            or not math.isfinite(total_timeout_seconds)
            or not 0 < total_timeout_seconds <= 300
        ):
            raise ValueError("total_timeout_seconds must be finite and in (0, 300] seconds")
        if (
            not isinstance(retryable_errors, tuple)
            or not retryable_errors
            or any(not isinstance(error, type) or not issubclass(error, Exception)
                   for error in retryable_errors)
        ):
            raise ValueError("retryable_errors must be a non-empty tuple of Exception types")

        entry = self._entry(server_id)
        if self._closing:
            raise RuntimeError("MCP server registry is shutting down")
        if not entry.enabled:
            raise RuntimeError("MCP server is disabled")

        # Do not replace a transport whose cleanup failed: its lifecycle is
        # uncertain, so the caller must resolve that failure explicitly.
        await self.disconnect(server_id)
        last_error: Exception | None = None
        # Bound the complete recovery operation, not just each backoff sleep.
        # The timeout also covers subprocess startup and capability discovery.
        async with asyncio.timeout(total_timeout_seconds):
            for attempt in range(max_attempts):
                if self._closing:
                    raise RuntimeError("MCP server registry is shutting down")
                if not entry.enabled:
                    raise RuntimeError("MCP server is disabled")
                try:
                    return await self.connect(server_id)
                except asyncio.CancelledError:
                    raise
                except retryable_errors as exc:
                    last_error = exc
                    if attempt + 1 < max_attempts:
                        delay = min(base_delay * (2**attempt), max_delay)
                        await asyncio.sleep(delay)
                except Exception:
                    # Invalid schemas, denied configuration and protocol mismatches
                    # cannot be repaired by reopening the same server repeatedly.
                    raise

        assert last_error is not None
        raise last_error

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
                    # A disconnected server's cached tools are not callable
                    # capabilities. Remove them and advance the policy epoch.
                    self.catalog.update(server_id, [])
            else:
                entry.state = ServerState.DISCONNECTED if entry.enabled else ServerState.DISABLED
                self.catalog.update(server_id, [])

    async def set_enabled(self, server_id: str, enabled: bool) -> None:
        entry = self._entry(server_id)
        async with entry.lock:
            if enabled == entry.enabled:
                return
            if not enabled and entry.connection is not None:
                manager = entry.connection
                entry.connection = None
                try:
                    await manager.__aexit__(None, None, None)
                finally:
                    entry.enabled = False
                    entry.state = ServerState.DISABLED
                    self.catalog.update(server_id, [])
                return
            entry.enabled = enabled
            entry.state = ServerState.DISCONNECTED if enabled else ServerState.DISABLED
            if not enabled:
                # Disabling an already-disconnected/failed server must also
                # revoke its cached tools and advance the catalog policy epoch.
                self.catalog.update(server_id, [])

    async def status(self, server_id: str) -> ServerState:
        entry = self._entry(server_id)
        async with entry.lock:
            return entry.state

    async def close(self) -> None:
        """Close every registered transport, even when one cleanup fails."""
        async with self._registry_lock:
            self._closing = True
            server_ids = tuple(self._entries)

        errors: list[Exception] = []
        for server_id in server_ids:
            try:
                await self.disconnect(server_id)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise ExceptionGroup("one or more MCP transports failed to close", errors)

    def _entry(self, server_id: str) -> _Entry:
        try:
            return self._entries[server_id]
        except KeyError as exc:
            raise KeyError(f"unknown MCP server: {server_id}") from exc
