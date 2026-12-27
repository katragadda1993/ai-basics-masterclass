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


def test_workers_in_same_deployment_share_epoch_without_invalidating_each_other(tmp_path):
    state = str(tmp_path / "catalog.sqlite3")
    tools = [_tool("Original operation")]
    first = CatalogCache(state_path=state, deployment_epoch="deployment-2026-12-28")
    first.update("local", tools, risk_overrides={"write_record": "write"})
    first_fingerprint = first.fingerprint("local")

    # A second worker joining the same deployment must not rotate the epoch.
    second = CatalogCache(state_path=state, deployment_epoch="deployment-2026-12-28")
    second.update("local", tools, risk_overrides={"write_record": "write"})

    assert second.fingerprint("local") == first_fingerprint
    assert first.fingerprint("local") == first_fingerprint


def test_new_deployment_epoch_invalidates_previous_worker_fingerprint(tmp_path):
    state = str(tmp_path / "catalog.sqlite3")
    tools = [_tool("Original operation")]
    first = CatalogCache(state_path=state, deployment_epoch="deployment-one")
    first.update("local", tools, risk_overrides={"write_record": "write"})
    old_fingerprint = first.fingerprint("local")

    restarted = CatalogCache(state_path=state, deployment_epoch="deployment-two")
    restarted.update("local", tools, risk_overrides={"write_record": "write"})

    assert restarted.fingerprint("local") != old_fingerprint
    # The old worker may still serve an identical schema, but its approval
    # fingerprint must move to the new deployment epoch as well.
    assert first.fingerprint("local") != old_fingerprint


def test_deployment_epoch_rejects_empty_or_oversized_values(tmp_path):
    with pytest.raises(ValueError, match="deployment_epoch"):
        CatalogCache(state_path=str(tmp_path / "empty.sqlite3"), deployment_epoch=" ")
    with pytest.raises(ValueError, match="deployment_epoch"):
        CatalogCache(state_path=str(tmp_path / "long.sqlite3"), deployment_epoch="x" * 129)
