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
