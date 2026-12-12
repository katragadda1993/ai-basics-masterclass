from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost
from agent_platform.mcp.manager import MCPManager
from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig


class Connection:
    instances: list["Connection"] = []

    def __init__(self, config, **kwargs):
        self.config = config
        self.closed = False
        self.instances.append(self)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def list_tools(self):
        return []

    async def list_resources(self):
        return []

    async def list_prompts(self):
        return []


@pytest.fixture
def setup(tmp_path: Path):
    Connection.instances.clear()
    registry = MCPRegistry(tmp_path / "servers.json")
    registry.upsert(MCPServerConfig(
        name="local", transport="stdio", command="/usr/bin/python3", enabled=True
    ))
    manager = MCPManager(
        registry, workspace_root=tmp_path,
        allowed_commands=frozenset({"/usr/bin/python3"}),
        connection_factory=Connection,
    )
    return registry, manager


@pytest.mark.asyncio
async def test_reconcile_stops_disabled_server(setup):
    registry, manager = setup
    await manager.start("local")
    original = Connection.instances[0]
    registry.upsert(registry.list()[0].model_copy(update={"enabled": False}))

    status = await manager.reconcile()

    assert status[0].state == "stopped"
    assert original.closed
    assert not manager._connections


@pytest.mark.asyncio
async def test_reconcile_stops_removed_server(setup):
    registry, manager = setup
    await manager.start("local")
    original = Connection.instances[0]
    registry.remove("local")

    status = await manager.reconcile()

    assert status[0].state == "stopped"
    assert original.closed
    assert not manager._connections


@pytest.mark.asyncio
async def test_reconcile_replaces_changed_configuration(setup):
    registry, manager = setup
    await manager.start("local")
    original = Connection.instances[0]
    registry.upsert(registry.list()[0].model_copy(update={"args": ("--safe-mode",)}))

    status = await manager.reconcile()

    assert status[0].state == "connected"
    assert original.closed
    assert len(Connection.instances) == 2
    assert Connection.instances[1].config.args == ("--safe-mode",)


@pytest.mark.asyncio
async def test_reconcile_fails_closed_when_rotated_secret_missing(setup, monkeypatch):
    registry, manager = setup
    registry.upsert(registry.list()[0].model_copy(
        update={"env_refs": {"TOKEN": "MCP_TEST_TOKEN"}}
    ))
    monkeypatch.setenv("MCP_TEST_TOKEN", "before")
    await manager.start("local")
    original = Connection.instances[0]
    monkeypatch.delenv("MCP_TEST_TOKEN")

    status = await manager.reconcile()

    assert status[0].state == "stopped"
    assert original.closed
    assert not manager._connections


@pytest.mark.asyncio
async def test_reconcile_does_not_start_replacement_if_stale_stop_fails(setup):
    registry, manager = setup
    await manager.start("local")
    original = Connection.instances[0]
    calls = 0

    async def fail_close(*args):
        nonlocal calls
        calls += 1
        raise OSError("close failed")

    original.__aexit__ = fail_close
    registry.upsert(registry.list()[0].model_copy(update={"args": ("--new",)}))

    with pytest.raises(RuntimeError, match="could not be stopped"):
        await manager.reconcile()

    assert calls == 1
    assert len(Connection.instances) == 1
    assert manager._connections["local"] is original


@pytest.mark.asyncio
async def test_reconcile_propagates_cancellation_during_startup(setup, monkeypatch):
    registry, manager = setup

    async def cancel_start(name):
        raise asyncio.CancelledError

    monkeypatch.setattr(manager, "start", cancel_start)

    with pytest.raises(asyncio.CancelledError):
        await manager.reconcile()



@pytest.mark.asyncio
async def test_reconcile_cancellation_does_not_start_later_servers(setup, monkeypatch):
    registry, manager = setup
    registry.upsert(MCPServerConfig(
        name="later", transport="stdio", command="/usr/bin/python3", enabled=True
    ))
    calls: list[str] = []

    async def cancel_first(name):
        calls.append(name)
        raise asyncio.CancelledError

    monkeypatch.setattr(manager, "start", cancel_first)

    with pytest.raises(asyncio.CancelledError):
        await manager.reconcile()

    assert calls == ["local"]
    assert not manager._connections



@pytest.mark.asyncio
async def test_refresh_cancellation_invalidates_catalog_and_propagates(setup):
    _, manager = setup
    catalog = CatalogCache()
    manager.bind_invocation(catalog, MCPHost(catalog))
    await manager.start("local")
    connection = Connection.instances[0]
    catalog.update("local", [{
        "name": "read",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    }])

    async def cancelled_discovery():
        raise asyncio.CancelledError

    connection.list_tools = cancelled_discovery

    with pytest.raises(asyncio.CancelledError):
        await manager.refresh_catalog("local")

    assert catalog.get("local") is None
    assert manager.status()[0].state == "error"
    assert manager._connections["local"] is connection
