"""Explicit MCP connection lifecycle manager.

Configuration never starts a process by itself. Operators call start() after
reviewing the server entry; secrets are resolved only at the connection boundary.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig
from agent_platform.mcp.sdk_client import MCPConnection, MCPServerConfig as SDKConfig
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import Invocation, MCPHost
from agent_platform.mcp.policy import ToolGrant


# Process-local key prevents low-entropy credentials from being recovered by
# comparing stored fingerprints against an offline dictionary of SHA-256 hashes.
_FINGERPRINT_KEY = secrets.token_bytes(32)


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
        startup_timeout: float = 30.0,
    ) -> None:
        if startup_timeout <= 0:
            raise ValueError("startup_timeout must be positive")
        self.registry = registry
        self.workspace_root = workspace_root.resolve(strict=True)
        self.allowed_commands = allowed_commands
        self.allowed_http_hosts = allowed_http_hosts
        self.connection_factory = connection_factory
        self.startup_timeout = startup_timeout
        self._connections: dict[str, Any] = {}
        self._config_fingerprints: dict[str, str] = {}
        self._status: dict[str, ServerStatus] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()
        # Once bound, this manager is the only supported catalog/dispatch path.
        # The existing per-server lock is the generation lease: refresh, stop,
        # and invocation for one server serialize; different servers do not.
        self._catalog: CatalogCache | None = None
        self._host: MCPHost | None = None

    async def _lock_for(self, name: str) -> asyncio.Lock:
        async with self._guard:
            return self._locks.setdefault(name.casefold(), asyncio.Lock())

    def _config_and_fingerprint(self, entry: MCPServerConfig) -> tuple[SDKConfig, str]:
        """Build transport config and identity from one immutable secret snapshot.

        Resolving credentials twice creates a TOCTOU gap: a rotation between
        connection creation and fingerprinting could bind the old credential
        while recording the new credential's identity.
        """
        resolved_env: dict[str, str] = {}
        secret_digests: dict[str, str | None] = {}
        for key, reference in sorted(entry.env_refs.items()):
            value = os.environ.get(reference)
            if value is None:
                raise ValueError(f"Required environment reference {reference!r} is not set")
            resolved_env[key] = value
            secret_digests[key] = hmac.new(
                _FINGERPRINT_KEY, value.encode("utf-8"), hashlib.sha256
            ).hexdigest()

        sdk_config = SDKConfig(
            server_id=entry.name,
            transport=entry.transport,
            command=entry.command,
            args=entry.args,
            cwd=str(self.workspace_root),
            workspace_root=str(self.workspace_root),
            env=resolved_env,
            endpoint=entry.endpoint,
        )
        payload = {
            "config": entry.model_dump(mode="json"),
            "resolved_env_digests": secret_digests,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True)
        fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return sdk_config, fingerprint

    def _config_fingerprint(self, entry: MCPServerConfig) -> str:
        """Return current config identity without retaining resolved plaintext."""
        return self._config_and_fingerprint(entry)[1]

    def bind_invocation(self, catalog: CatalogCache, host: MCPHost) -> None:
        """Bind the shared catalog/host before starting managed connections."""
        if self._connections:
            raise RuntimeError("Bind the MCP invocation boundary before starting servers")
        if host._catalog is not catalog:
            raise ValueError("MCPHost must use the manager's exact CatalogCache instance")
        self._catalog = catalog
        self._host = host

    @staticmethod
    def _plain_tools(tools: list[Any]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for tool in tools:
            if isinstance(tool, dict):
                item = tool
            elif hasattr(tool, "model_dump"):
                item = tool.model_dump(by_alias=True, exclude_none=True)
            else:
                raise ValueError("MCP SDK returned an unsupported tool definition")
            result.append(item)
        return result

    async def refresh_catalog(self, name: str) -> ServerStatus:
        """Rediscover and atomically publish a catalog under the server lease."""
        if self._catalog is None:
            raise RuntimeError("MCP invocation boundary is not bound")
        key = name.casefold()
        lock = await self._lock_for(name)
        async with lock:
            connection = self._connections.get(key)
            if connection is None:
                raise RuntimeError("MCP server is not connected")
            current = self._status[key]
            try:
                async with asyncio.TaskGroup() as group:
                    tools_task = group.create_task(connection.list_tools())
                    resources_task = group.create_task(connection.list_resources())
                    prompts_task = group.create_task(connection.list_prompts())
                tools = tools_task.result()
                resources = resources_task.result()
                prompts = prompts_task.result()
                normalized_tools = self._plain_tools(tools)
                self._catalog.update(current.name, normalized_tools)
            except BaseException as exc:
                # A failed refresh cannot leave an old permission/schema snapshot
                # usable against a server whose current capabilities are unknown.
                self._catalog.invalidate(current.name)
                self._status[key] = ServerStatus(
                    current.name, "error", error=type(exc).__name__
                )
                raise
            status = ServerStatus(current.name, "connected", len(tools), len(resources), len(prompts))
            self._status[key] = status
            return status

    async def invoke(
        self, *, server_id: str, tool_name: str, arguments: dict[str, Any],
        grant: ToolGrant | None, approval_id: str | None = None,
    ) -> Invocation:
        """Serialize policy, approval, catalog generation and dispatch as one lease."""
        if self._host is None:
            raise RuntimeError("MCP invocation boundary is not bound")
        key = server_id.casefold()
        lock = await self._lock_for(server_id)
        async with lock:
            connection = self._connections.get(key)
            current = self._status.get(key)
            if connection is None or current is None or current.state != "connected":
                raise RuntimeError("MCP server is not connected and healthy")
            # Registry disablement is a live revocation, not merely a startup
            # setting. Re-read it under the same per-server lease so an operator
            # can prevent further dispatch without racing an in-flight invocation.
            entry = next((item for item in self.registry.list()
                          if item.name.casefold() == key), None)
            if entry is None or not entry.enabled:
                raise PermissionError("MCP server is disabled or no longer registered")
            if self._config_fingerprints.get(key) != self._config_fingerprint(entry):
                raise PermissionError(
                    "MCP server configuration changed; stop and restart the connection"
                )
            canonical_server_id = current.name
            return await self._host.invoke(
                server_id=canonical_server_id, tool_name=tool_name, arguments=arguments,
                grant=grant, transport=connection, approval_id=approval_id,
            )

    async def start(self, name: str) -> ServerStatus:
        lock = await self._lock_for(name)
        async with lock:
            key = name.casefold()
            if key in self._connections:
                existing = self._status.get(key)
                if existing is not None and existing.state == "connected":
                    # Idempotent start is safe only while the registered
                    # configuration (including resolved secret identity) is
                    # unchanged. Otherwise the old child/remote session remains
                    # owned but must not be represented as the desired config.
                    entry = next(
                        (item for item in self.registry.list()
                         if item.name.casefold() == key), None
                    )
                    if entry is None or not entry.enabled:
                        raise PermissionError(
                            "MCP server is disabled or removed; reconcile to stop the live connection"
                        )
                    if self._config_fingerprints.get(key) != self._config_fingerprint(entry):
                        raise PermissionError(
                            "MCP server configuration changed; reconcile before starting again"
                        )
                    return existing
                # A failed refresh can leave a transport owned but unhealthy.
                # Reconcile must be able to recover it: close the old session
                # before replacing it, and retain ownership if cleanup fails.
                stale_connection = self._connections[key]
                try:
                    await stale_connection.__aexit__(None, None, None)
                except BaseException as exc:
                    if self._catalog is not None and existing is not None:
                        self._catalog.invalidate(existing.name)
                    self._status[key] = ServerStatus(
                        existing.name if existing else name, "error",
                        error=type(exc).__name__,
                    )
                    raise
                self._connections.pop(key, None)
                self._config_fingerprints.pop(key, None)
                if self._catalog is not None and existing is not None:
                    self._catalog.invalidate(existing.name)
            entry = next((item for item in self.registry.list()
                          if item.name.casefold() == key), None)
            if entry is None:
                raise KeyError(f"Unknown MCP server: {name}")
            if not entry.enabled:
                raise PermissionError("MCP server is disabled in the registry")
            self._status[key] = ServerStatus(entry.name, "starting")
            connection = None
            try:
                async with asyncio.timeout(self.startup_timeout):
                    sdk_config, config_fingerprint = self._config_and_fingerprint(entry)
                    connection = self.connection_factory(
                        sdk_config,
                        allowed_commands=self.allowed_commands,
                        allowed_http_hosts=self.allowed_http_hosts,
                    )
                    await connection.__aenter__()
                    # TaskGroup cancels sibling discovery calls on the first
                    # failure, avoiding background work against a closing session.
                    async with asyncio.TaskGroup() as group:
                        tools_task = group.create_task(connection.list_tools())
                        resources_task = group.create_task(connection.list_resources())
                        prompts_task = group.create_task(connection.list_prompts())
                    tools = tools_task.result()
                    resources = resources_task.result()
                    prompts = prompts_task.result()
                # Configuration may be edited or credentials rotated while the
                # handshake/discovery awaits the remote server. Do not publish a
                # live session whose identity is already stale at startup.
                # Re-read the registry after the awaited handshake. The original
                # Pydantic entry is an immutable snapshot; fingerprinting it again
                # would miss an operator replacing/removing/disabling that entry.
                current_entry = next(
                    (item for item in self.registry.list()
                     if item.name.casefold() == key), None
                )
                if (
                    current_entry is None
                    or not current_entry.enabled
                    or self._config_fingerprint(current_entry) != config_fingerprint
                ):
                    raise PermissionError(
                        "MCP server configuration changed during connection startup"
                    )
                if self._catalog is not None:
                    self._catalog.update(entry.name, self._plain_tools(tools))
                self._connections[key] = connection
                self._config_fingerprints[key] = config_fingerprint
                status = ServerStatus(entry.name, "connected", len(tools),
                                      len(resources), len(prompts))
                self._status[key] = status
                return status
            except BaseException as exc:
                cleanup_error: BaseException | None = None
                if connection is not None:
                    try:
                        await connection.__aexit__(type(exc), exc, exc.__traceback__)
                    except BaseException as close_exc:
                        # Retain ownership when cleanup fails (including a
                        # second cancellation). An operator can retry stop()
                        # rather than orphaning a child process/session.
                        cleanup_error = close_exc
                        self._connections[key] = connection
                state = "error" if cleanup_error is not None else (
                    "stopped" if isinstance(exc, asyncio.CancelledError) else "error"
                )
                error_name = type(cleanup_error or exc).__name__
                self._status[key] = ServerStatus(
                    entry.name, state,
                    error=error_name if state == "error" else None,
                )
                raise

    async def stop(self, name: str) -> ServerStatus:
        lock = await self._lock_for(name)
        async with lock:
            key = name.casefold()
            connection = self._connections.get(key)
            current = self._status.get(key, ServerStatus(name, "stopped"))
            if connection is None:
                # Idempotent stop also repairs any stale catalog left by an
                # interrupted/legacy lifecycle transition. A disconnected
                # server must never leave schemas selectable for invocation.
                self._config_fingerprints.pop(key, None)
                if self._catalog is not None:
                    self._catalog.invalidate(current.name)
                stopped = ServerStatus(current.name, "stopped")
                self._status[key] = stopped
                return stopped

            # Keep the handle registered until transport shutdown succeeds.
            # If __aexit__ raises, an operator can retry cleanup instead of
            # losing the only reference to a possibly-live subprocess/session.
            try:
                await connection.__aexit__(None, None, None)
            except BaseException as exc:
                self._status[key] = ServerStatus(
                    current.name, "error", current.tools, current.resources,
                    current.prompts, type(exc).__name__
                )
                raise

            self._connections.pop(key, None)
            self._config_fingerprints.pop(key, None)
            if self._catalog is not None:
                self._catalog.invalidate(current.name)
            stopped = ServerStatus(current.name, "stopped")
            self._status[key] = stopped
            return stopped

    async def reconcile(self) -> list[ServerStatus]:
        """Converge live connections to the current registry snapshot.

        Disabled, removed, or changed servers are stopped before any enabled
        entries are started. A missing rotated secret is treated as a changed
        identity and therefore fails closed. This is an explicit lifecycle
        operation; registry edits alone never spawn processes.
        """
        entries = self.registry.list()
        desired = {item.name.casefold(): item for item in entries}
        failures: list[Exception] = []

        # Stop stale sessions first so an old capability set cannot overlap
        # with a replacement session under the same logical server identity.
        for current in self.status():
            key = current.name.casefold()
            entry = desired.get(key)
            connection_exists = key in self._connections
            if not connection_exists:
                continue
            stale = entry is None or not entry.enabled
            if not stale:
                try:
                    stale = (
                        self._config_fingerprints.get(key)
                        != self._config_fingerprint(entry)
                    )
                except (ValueError, OSError):
                    stale = True
            if stale:
                try:
                    await self.stop(current.name)
                except Exception as exc:
                    failures.append(exc)

        # A failed stop must prevent replacement startup: otherwise two
        # processes/sessions could remain active for one server identity.
        if failures:
            raise RuntimeError(
                f"{len(failures)} stale MCP connection(s) could not be stopped"
            ) from failures[0]

        for entry in entries:
            if not entry.enabled:
                continue
            try:
                await self.start(entry.name)
            except Exception as exc:
                failures.append(exc)
        if failures:
            raise RuntimeError(
                f"{len(failures)} enabled MCP connection(s) could not be started"
            ) from failures[0]
        return self.status()

    def status(self) -> list[ServerStatus]:
        return sorted(self._status.values(), key=lambda item: item.name.casefold())

    async def close(self) -> None:
        results = await asyncio.gather(
            *(self.stop(status.name) for status in self.status()
              if status.state in {"connected", "error", "starting"}),
            return_exceptions=True,
        )
        failures = [item for item in results if isinstance(item, BaseException)]
        if failures:
            raise RuntimeError(f"{len(failures)} MCP connection(s) failed to close")
