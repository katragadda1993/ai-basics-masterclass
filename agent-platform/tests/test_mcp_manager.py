from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from agent_platform.mcp.manager import MCPManager
from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig


class FakeConnection:
    def __init__(self, config, **kwargs):
        self.config = config
        self.entered = False
        self.closed = False

    async def __aenter__(self):
        self.entered = True
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def list_tools(self):
        return [{"name": "read"}]

    async def list_resources(self):
        return []

    async def list_prompts(self):
        return [{"name": "summarize"}]


@pytest.fixture
def manager(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True,
                                    env_refs={"API_TOKEN": "TEST_MCP_TOKEN"}))
    monkeypatch.setenv("TEST_MCP_TOKEN", "secret-value")
    return MCPManager(registry, workspace_root=tmp_path,
                      allowed_commands=frozenset({"/usr/bin/python3"}),
                      connection_factory=FakeConnection)


@pytest.mark.asyncio
async def test_start_discovers_capabilities_and_stop_closes(manager):
    status = await manager.start("local")
    assert (status.state, status.tools, status.resources, status.prompts) == (
        "connected", 1, 0, 1
    )
    assert "secret-value" not in repr(manager.status())
    stopped = await manager.stop("local")
    assert stopped.state == "stopped"


@pytest.mark.asyncio
async def test_disabled_server_cannot_start(manager):
    entry = manager.registry.list()[0]
    manager.registry.upsert(entry.model_copy(update={"enabled": False}))
    with pytest.raises(PermissionError):
        await manager.start("local")


@pytest.mark.asyncio
async def test_repeated_start_rejects_server_disabled_while_connected(manager):
    await manager.start("local")
    entry = manager.registry.list()[0]
    manager.registry.upsert(entry.model_copy(update={"enabled": False}))

    with pytest.raises(PermissionError, match="disabled or removed"):
        await manager.start("local")

    # The existing process remains owned until explicit reconcile/stop; it is
    # never silently treated as a connection for the disabled configuration.
    assert manager.status()[0].state == "connected"
    await manager.stop("local")


@pytest.mark.asyncio
async def test_repeated_start_rejects_changed_configuration(manager):
    await manager.start("local")
    entry = manager.registry.list()[0]
    manager.registry.upsert(entry.model_copy(update={"args": ("--changed",)}))

    with pytest.raises(PermissionError, match="configuration changed"):
        await manager.start("local")

    assert manager.status()[0].state == "connected"
    await manager.reconcile()
    assert manager.status()[0].state == "connected"
    await manager.close()


@pytest.mark.asyncio
async def test_missing_secret_reference_fails_closed(manager, monkeypatch):
    monkeypatch.delenv("TEST_MCP_TOKEN")
    with pytest.raises(ValueError, match="not set"):
        await manager.start("local")
    assert manager.status()[0].state == "error"


@pytest.mark.asyncio
async def test_concurrent_start_creates_one_connection(manager):
    results = await asyncio.gather(manager.start("local"), manager.start("local"))
    assert results[0] == results[1]
    assert len(manager._connections) == 1
    await manager.close()
    assert manager.status()[0].state == "stopped"


@pytest.mark.asyncio
async def test_startup_timeout_closes_partial_connection(manager):
    instances = []

    class SlowConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            instances.append(self)

        async def list_tools(self):
            await asyncio.sleep(1)
            return []

    manager.connection_factory = SlowConnection
    manager.startup_timeout = 0.01
    with pytest.raises(TimeoutError):
        await manager.start("local")
    assert instances and instances[0].closed
    assert manager.status()[0].state == "error"
    assert manager.status()[0].error == "TimeoutError"


@pytest.mark.asyncio
async def test_failed_discovery_cancels_sibling_and_closes(manager):
    sibling_cancelled = asyncio.Event()
    instances = []

    class FailingConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            instances.append(self)

        async def list_tools(self):
            raise ValueError("untrusted server error")

        async def list_resources(self):
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                sibling_cancelled.set()
                raise

    manager.connection_factory = FailingConnection
    with pytest.raises(ExceptionGroup):
        await manager.start("local")
    assert sibling_cancelled.is_set()
    assert instances[0].closed
    assert manager.status()[0].error == "ExceptionGroup"


@pytest.mark.asyncio
async def test_failed_stop_retains_connection_for_cleanup_retry(manager):
    instances = []

    class FlakyCloseConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            self.close_attempts = 0
            instances.append(self)

        async def __aexit__(self, *args):
            self.close_attempts += 1
            if self.close_attempts == 1:
                raise OSError("sensitive transport detail")
            self.closed = True

    manager.connection_factory = FlakyCloseConnection
    await manager.start("local")
    with pytest.raises(OSError):
        await manager.stop("local")

    assert len(manager._connections) == 1
    status = manager.status()[0]
    assert status.state == "error"
    assert status.error == "OSError"
    assert "sensitive transport detail" not in repr(status)

    stopped = await manager.stop("local")
    assert stopped.state == "stopped"
    assert not manager._connections
    assert instances[0].close_attempts == 2


@pytest.mark.asyncio
async def test_refresh_waits_for_active_dispatch_generation_lease(tmp_path, monkeypatch):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk, Decision

    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True))
    entered = asyncio.Event()
    release = asyncio.Event()

    class BlockingConnection(FakeConnection):
        async def list_tools(self):
            return [{"name": "read", "inputSchema": {"type": "object", "properties": {},
                                                       "additionalProperties": False}}]

        async def call_tool(self, name, arguments):
            entered.set()
            await release.wait()
            return {"content": [{"type": "text", "text": "ok"}]}

    manager = MCPManager(registry, workspace_root=tmp_path,
                         allowed_commands=frozenset({"/usr/bin/python3"}),
                         connection_factory=BlockingConnection)
    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")

    grant = ToolGrant("local", "read", ToolRisk.READ, allow_read=True)
    invocation = asyncio.create_task(manager.invoke(
        server_id="local", tool_name="read", arguments={}, grant=grant
    ))
    await entered.wait()
    refresh = asyncio.create_task(manager.refresh_catalog("local"))
    await asyncio.sleep(0)
    assert not refresh.done(), "refresh must not publish during active dispatch"
    release.set()
    result = await invocation
    assert result.decision is Decision.ALLOW
    assert (await refresh).state == "connected"
    await manager.close()
    assert catalog.get("local") is None


@pytest.mark.asyncio
async def test_manager_rejects_invocation_when_disconnected(tmp_path):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost

    registry = MCPRegistry(tmp_path / "servers.json")
    manager = MCPManager(registry, workspace_root=tmp_path)
    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    with pytest.raises(RuntimeError, match="not connected"):
        await manager.invoke(server_id="missing", tool_name="x", arguments={},
                             grant=None)


@pytest.mark.asyncio
async def test_generation_lease_isolated_between_servers(tmp_path):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk, Decision

    registry = MCPRegistry(tmp_path / "servers.json")
    for name in ("alpha", "beta"):
        registry.upsert(MCPServerConfig(name=name, transport="stdio",
                                        command="/usr/bin/python3", enabled=True))
    entered = asyncio.Event()
    release = asyncio.Event()

    class TwoServerConnection(FakeConnection):
        async def list_tools(self):
            return [{"name": "read", "inputSchema": {
                "type": "object", "properties": {}, "additionalProperties": False
            }}]

        async def call_tool(self, name, arguments):
            if self.config.server_id == "alpha":
                entered.set()
                await release.wait()
            return {"content": [{"type": "text", "text": self.config.server_id}]}

    manager = MCPManager(registry, workspace_root=tmp_path,
                         allowed_commands=frozenset({"/usr/bin/python3"}),
                         connection_factory=TwoServerConnection)
    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await asyncio.gather(manager.start("alpha"), manager.start("beta"))

    active = asyncio.create_task(manager.invoke(
        server_id="alpha", tool_name="read", arguments={},
        grant=ToolGrant("alpha", "read", ToolRisk.READ, allow_read=True)
    ))
    await entered.wait()

    # A long call on alpha must not block beta's catalog refresh.
    beta_refresh = await asyncio.wait_for(manager.refresh_catalog("beta"), timeout=0.2)
    assert beta_refresh.state == "connected"
    release.set()
    assert (await active).decision is Decision.ALLOW
    await manager.close()


@pytest.mark.asyncio
async def test_cancelled_waiter_does_not_poison_server_generation_lock(tmp_path):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk

    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True))
    entered = asyncio.Event()
    release = asyncio.Event()

    class BlockingConnection(FakeConnection):
        async def list_tools(self):
            return [{"name": "read", "inputSchema": {
                "type": "object", "properties": {}, "additionalProperties": False
            }}]

        async def call_tool(self, name, arguments):
            entered.set()
            await release.wait()
            return {"content": [{"type": "text", "text": "ok"}]}

    manager = MCPManager(registry, workspace_root=tmp_path,
                         allowed_commands=frozenset({"/usr/bin/python3"}),
                         connection_factory=BlockingConnection)
    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    grant = ToolGrant("local", "read", ToolRisk.READ, allow_read=True)

    active = asyncio.create_task(manager.invoke(
        server_id="local", tool_name="read", arguments={}, grant=grant
    ))
    await entered.wait()
    waiter = asyncio.create_task(manager.refresh_catalog("local"))
    await asyncio.sleep(0)
    waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter

    release.set()
    await active
    assert (await manager.refresh_catalog("local")).state == "connected"
    await manager.close()


@pytest.mark.asyncio
async def test_cancelled_invocation_releases_generation_lease_and_keeps_connection(tmp_path):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk, Decision

    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True))
    entered = asyncio.Event()
    cancelled = asyncio.Event()

    class CancellableConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            self.calls = 0

        async def list_tools(self):
            return [{"name": "read", "inputSchema": {
                "type": "object", "properties": {}, "additionalProperties": False
            }}]

        async def call_tool(self, name, arguments):
            self.calls += 1
            if self.calls == 1:
                entered.set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    cancelled.set()
                    raise
            return {"content": [{"type": "text", "text": "recovered"}]}

    manager = MCPManager(registry, workspace_root=tmp_path,
                         allowed_commands=frozenset({"/usr/bin/python3"}),
                         connection_factory=CancellableConnection)
    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    grant = ToolGrant("local", "read", ToolRisk.READ, allow_read=True)

    active = asyncio.create_task(manager.invoke(
        server_id="local", tool_name="read", arguments={}, grant=grant
    ))
    await entered.wait()
    active.cancel()
    with pytest.raises(asyncio.CancelledError):
        await active

    assert cancelled.is_set()
    assert manager.status()[0].state == "connected"
    assert (await manager.refresh_catalog("local")).state == "connected"
    result = await manager.invoke(
        server_id="local", tool_name="read", arguments={}, grant=grant
    )
    assert result.decision is Decision.ALLOW
    await manager.close()


@pytest.mark.asyncio
async def test_cancelled_shutdown_retains_connection_for_cleanup_retry(tmp_path):
    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True))
    closing = asyncio.Event()
    instances = []

    class CancellableCloseConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            self.close_attempts = 0
            instances.append(self)

        async def __aexit__(self, *args):
            self.close_attempts += 1
            if self.close_attempts == 1:
                closing.set()
                await asyncio.Event().wait()
            self.closed = True

    manager = MCPManager(registry, workspace_root=tmp_path,
                         allowed_commands=frozenset({"/usr/bin/python3"}),
                         connection_factory=CancellableCloseConnection)
    await manager.start("local")

    shutdown = asyncio.create_task(manager.stop("local"))
    await closing.wait()
    shutdown.cancel()
    with pytest.raises(asyncio.CancelledError):
        await shutdown

    assert len(manager._connections) == 1
    status = manager.status()[0]
    assert status.state == "error"
    assert status.error == "CancelledError"

    stopped = await manager.stop("local")
    assert stopped.state == "stopped"
    assert not manager._connections
    assert instances[0].close_attempts == 2

@pytest.mark.asyncio
async def test_cancelled_startup_retains_connection_when_cleanup_fails(tmp_path):
    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True))
    discovery = asyncio.Event()
    cleanup = asyncio.Event()
    instances = []

    class InterruptedStartupConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            self.close_attempts = 0
            instances.append(self)

        async def list_tools(self):
            discovery.set()
            await asyncio.Event().wait()

        async def __aexit__(self, *args):
            self.close_attempts += 1
            if self.close_attempts == 1:
                cleanup.set()
                await asyncio.Event().wait()
            self.closed = True

    manager = MCPManager(
        registry, workspace_root=tmp_path,
        allowed_commands=frozenset({"/usr/bin/python3"}),
        connection_factory=InterruptedStartupConnection,
    )
    startup = asyncio.create_task(manager.start("local"))
    await discovery.wait()
    startup.cancel()
    # The first cancellation interrupts discovery; inject another while the
    # compensating close is blocked to exercise the ownership-retention path.
    await cleanup.wait()
    startup.cancel()
    with pytest.raises(asyncio.CancelledError):
        await startup

    assert cleanup.is_set()
    assert len(manager._connections) == 1
    assert manager.status()[0].state == "error"
    assert manager.status()[0].error == "CancelledError"

    stopped = await manager.stop("local")
    assert stopped.state == "stopped"
    assert not manager._connections
    assert instances[0].close_attempts == 2



@pytest.mark.asyncio
async def test_failed_refresh_invalidates_stale_catalog_and_blocks_invocation(tmp_path):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk

    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(name="local", transport="stdio",
                                    command="/usr/bin/python3", enabled=True))
    class RefreshFailureConnection(FakeConnection):
        fail_refresh = False
        async def list_tools(self):
            if self.fail_refresh:
                raise ValueError("untrusted discovery failure")
            return [{"name": "read", "inputSchema": {
                "type": "object", "properties": {}, "additionalProperties": False
            }}]
        async def call_tool(self, name, arguments):
            return {"content": [{"type": "text", "text": "ok"}]}

    manager = MCPManager(registry, workspace_root=tmp_path,
                         allowed_commands=frozenset({"/usr/bin/python3"}),
                         connection_factory=RefreshFailureConnection)
    catalog = CatalogCache()
    host = MCPHost(catalog)
    manager.bind_invocation(catalog, host)
    await manager.start("local")
    assert catalog.get("local") is not None
    manager._connections["local"].fail_refresh = True

    with pytest.raises(ExceptionGroup):
        await manager.refresh_catalog("local")

    assert catalog.get("local") is None
    assert manager.status()[0].state == "error"
    with pytest.raises(RuntimeError, match="not connected and healthy"):
        await manager.invoke(server_id="local", tool_name="read", arguments={},
                             grant=ToolGrant("local", "read", ToolRisk.READ, allow_read=True))

    manager._connections["local"].fail_refresh = False
    assert (await manager.refresh_catalog("local")).state == "connected"
    result = await manager.invoke(server_id="local", tool_name="read", arguments={},
                                  grant=ToolGrant("local", "read", ToolRisk.READ, allow_read=True))
    assert result.decision.value == "allow"
    await manager.close()


@pytest.mark.asyncio
async def test_registry_disable_revokes_invocation_without_reconnect(manager):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk

    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    entry = manager.registry.list()[0]
    manager.registry.upsert(entry.model_copy(update={"enabled": False}))

    with pytest.raises(PermissionError, match="disabled"):
        await manager.invoke(
            server_id="local", tool_name="read", arguments={},
            grant=ToolGrant("local", "read", ToolRisk.READ, allow_read=True),
        )

    # Revocation blocks new dispatch immediately; explicit stop still owns
    # and closes the already-running transport cleanly.
    assert manager.status()[0].state == "connected"
    assert (await manager.stop("local")).state == "stopped"


@pytest.mark.asyncio
async def test_config_change_revokes_live_session_until_explicit_restart(manager):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk

    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    original = manager.registry.list()[0]
    manager.registry.upsert(original.model_copy(update={"args": ("--changed",)}))

    with pytest.raises(PermissionError, match="configuration changed"):
        await manager.invoke(
            server_id="local", tool_name="read", arguments={},
            grant=ToolGrant("local", "read", ToolRisk.READ, allow_read=True),
        )

    # The old transport remains owned until explicitly stopped; a fresh start
    # captures the new configuration identity before calls are allowed again.
    assert manager.status()[0].state == "connected"
    await manager.stop("local")
    assert (await manager.start("local")).state == "connected"
    await manager.close()


@pytest.mark.asyncio
async def test_secret_rotation_revokes_live_session_without_exposing_secret(manager, monkeypatch):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost
    from agent_platform.mcp.policy import ToolGrant, ToolRisk

    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    old_fingerprint = manager._config_fingerprints["local"]

    monkeypatch.setenv("TEST_MCP_TOKEN", "rotated-secret-value")

    assert manager._config_fingerprint(manager.registry.list()[0]) != old_fingerprint
    assert "rotated-secret-value" not in repr(manager.status())
    assert "rotated-secret-value" not in repr(manager._config_fingerprints)

    with pytest.raises(PermissionError, match="configuration changed"):
        await manager.invoke(
            server_id="local", tool_name="read", arguments={},
            grant=ToolGrant("local", "read", ToolRisk.READ, allow_read=True),
        )

    await manager.stop("local")
    assert (await manager.start("local")).state == "connected"
    await manager.close()



def test_secret_fingerprint_uses_keyed_digest_not_offline_guessable_hash(manager):
    import hashlib
    import json

    entry = manager.registry.list()[0]
    fingerprint = manager._config_fingerprint(entry)
    legacy_payload = {
        "config": entry.model_dump(mode="json"),
        "resolved_env_digests": {
            "API_TOKEN": hashlib.sha256(b"secret-value").hexdigest()
        },
    }
    canonical = json.dumps(legacy_payload, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True)
    legacy_fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    assert fingerprint != legacy_fingerprint
    assert "secret-value" not in fingerprint


@pytest.mark.asyncio
async def test_start_fingerprints_the_exact_secret_snapshot_passed_to_transport(
    manager, monkeypatch
):
    received = []

    class RotatingConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            received.append(config.env["API_TOKEN"])
            # Simulate rotation after the transport has received its config.
            monkeypatch.setenv("TEST_MCP_TOKEN", "rotated-after-snapshot")

    manager.connection_factory = RotatingConnection
    await manager.start("local")

    assert received == ["secret-value"]
    # The connected session is bound to the original secret snapshot. A later
    # dispatch must detect rotation rather than blessing the old transport with
    # the new environment value's fingerprint.
    assert manager._config_fingerprints["local"] != manager._config_fingerprint(
        manager.registry.list()[0]
    )
    await manager.close()


@pytest.mark.asyncio
async def test_start_rejects_configuration_changed_during_discovery(manager):
    instances = []

    class MutatingDiscoveryConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            instances.append(self)

        async def list_tools(self):
            entry = manager.registry.list()[0]
            manager.registry.upsert(entry.model_copy(update={"args": ("changed",)}))
            return [{"name": "read"}]

    manager.connection_factory = MutatingDiscoveryConnection
    with pytest.raises(PermissionError, match="changed during connection startup"):
        await manager.start("local")

    assert len(instances) == 1
    assert instances[0].closed, "stale startup session must be cleaned up"
    assert not manager._connections, "stale session must never be published"
    assert "local" not in manager._config_fingerprints
    assert manager.status()[0].state == "error"


@pytest.mark.parametrize("change", ["disable", "remove"])
@pytest.mark.asyncio
async def test_start_revalidates_live_registry_enablement_and_presence(manager, change):
    instances = []

    class RegistryMutatingConnection(FakeConnection):
        def __init__(self, config, **kwargs):
            super().__init__(config, **kwargs)
            instances.append(self)

        async def list_tools(self):
            entry = manager.registry.list()[0]
            if change == "disable":
                manager.registry.upsert(entry.model_copy(update={"enabled": False}))
            else:
                manager.registry.remove(entry.name)
            return [{"name": "read"}]

    manager.connection_factory = RegistryMutatingConnection
    with pytest.raises(PermissionError, match="changed during connection startup"):
        await manager.start("local")

    assert instances[0].closed
    assert not manager._connections
    assert "local" not in manager._config_fingerprints


@pytest.mark.asyncio
async def test_repeated_stop_invalidates_stale_catalog_snapshot(manager):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost

    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    assert catalog.get("local") is not None

    await manager.stop("local")
    assert catalog.get("local") is None

    # Idempotent cleanup must preserve the disconnected invariant even if
    # a stale cache entry is reintroduced by recovery or an older process.
    catalog.update("local", [{
        "name": "read",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    }])
    await manager.stop("local")
    assert catalog.get("local") is None


@pytest.mark.asyncio
async def test_reconcile_restarts_transport_after_catalog_refresh_failure(manager):
    from agent_platform.mcp.catalog import CatalogCache
    from agent_platform.mcp.host import MCPHost

    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    original = manager._connections["local"]

    async def broken_tools():
        raise ValueError("temporary discovery failure")

    original.list_tools = broken_tools
    with pytest.raises(ExceptionGroup):
        await manager.refresh_catalog("local")
    assert manager.status()[0].state == "error"
    assert manager._connections["local"] is original

    # Reconcile now closes the retained unhealthy session before starting a
    # fresh one; it must not report a false healthy state for the old handle.
    status = await manager.reconcile()
    assert status[0].state == "connected"
    assert original.closed
    assert manager._connections["local"] is not original
    await manager.close()
