from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache


def _tool(description: str) -> dict:
    return {
        "name": "write_record",
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
    }


def test_persistent_catalog_generation_invalidates_approval_after_restart(tmp_path):
    state = str(tmp_path / "state" / "catalog.sqlite3")
    first = CatalogCache(state_path=state)
    tools = [_tool("Original operation")]
    first.update("local", tools, risk_overrides={"write_record": "write"})
    before_restart = first.fingerprint("local")

    restarted = CatalogCache(state_path=state)
    assert restarted.update(
        "local", tools, risk_overrides={"write_record": "write"}
    ) is False
    assert restarted.fingerprint("local") != before_restart


def test_persistent_generation_survives_a_to_b_to_a(tmp_path):
    state = str(tmp_path / "catalog.sqlite3")
    catalog = CatalogCache(state_path=state)
    original = [_tool("Original operation")]
    changed = [_tool("Changed operation")]
    catalog.update("local", original, risk_overrides={"write_record": "write"})
    original_fingerprint = catalog.fingerprint("local")

    assert catalog.update(
        "local", changed, risk_overrides={"write_record": "write"}
    )
    assert catalog.update(
        "local", original, risk_overrides={"write_record": "write"}
    )
    assert catalog.fingerprint("local") != original_fingerprint


def test_stale_worker_must_rediscover_after_another_worker_changes_catalog(tmp_path):
    state = str(tmp_path / "catalog.sqlite3")
    first = CatalogCache(state_path=state)
    first.update(
        "local", [_tool("Original operation")],
        risk_overrides={"write_record": "write"},
    )
    second = CatalogCache(state_path=state)
    second.update(
        "local", [_tool("Changed operation")],
        risk_overrides={"write_record": "write"},
    )

    with pytest.raises(ValueError, match="changed in another process"):
        first.fingerprint("local")
