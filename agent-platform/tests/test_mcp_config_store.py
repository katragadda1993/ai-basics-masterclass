from __future__ import annotations

import sqlite3

import pytest

from agent_platform.mcp.config_store import SQLiteMCPConfigStore
from agent_platform.mcp.sdk_client import MCPServerConfig


def sample(server_id="local"):
    return MCPServerConfig(
        server_id=server_id, transport="stdio", command="/usr/bin/python3",
        args=("-m", "example_mcp"), cwd="/workspace", workspace_root="/workspace",
    )


def test_config_store_round_trip_and_ordered_listing(tmp_path):
    store = SQLiteMCPConfigStore(tmp_path / "agent.sqlite3")
    store.put(sample("zeta"), enabled=False, risk_overrides={"publish": "consequential"})
    store.put(sample("alpha"), risk_overrides={"list": "read"})

    loaded = store.get("zeta")
    assert loaded is not None
    assert loaded.config == sample("zeta")
    assert loaded.enabled is False
    assert loaded.risk_overrides == {"publish": "consequential"}
    assert [item.config.server_id for item in store.list()] == ["alpha", "zeta"]


def test_config_store_upsert_is_idempotent_and_delete_reports_presence(tmp_path):
    store = SQLiteMCPConfigStore(tmp_path / "agent.sqlite3")
    store.put(sample(), enabled=False)
    store.put(sample(), enabled=True, risk_overrides={"read_items": "read"})
    assert len(store.list()) == 1
    assert store.get("local").enabled is True
    assert store.delete("local") is True
    assert store.delete("local") is False


@pytest.mark.parametrize("config,enabled,overrides", [
    (MCPServerConfig("bad", "http", "python3"), True, {}),
    (sample(), 1, {}),
    (sample(), True, {"publish": "read-write"}),
    (sample(), True, {"": "read"}),
    (MCPServerConfig("bad", "stdio", "python3", ("x\x00y",)), True, {}),
])
def test_config_store_rejects_unsafe_or_malformed_values(tmp_path, config, enabled, overrides):
    store = SQLiteMCPConfigStore(tmp_path / "agent.sqlite3")
    with pytest.raises(ValueError):
        store.put(config, enabled=enabled, risk_overrides=overrides)


def test_config_store_persists_only_explicit_non_secret_fields(tmp_path):
    path = tmp_path / "agent.sqlite3"
    store = SQLiteMCPConfigStore(path)
    store.put(sample())
    with sqlite3.connect(path) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(mcp_server_configs)")}
    assert "headers" not in columns
    assert "environment" not in columns
    assert "token" not in columns
