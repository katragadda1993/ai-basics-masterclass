from __future__ import annotations

from typing import Any

import pytest

from agent_platform.mcp.catalog import CatalogCache


def tool(name: str, description: str = "safe description") -> dict:
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    }


def test_catalog_rejects_too_many_tools_without_replacing_snapshot() -> None:
    cache = CatalogCache(max_tools=1)
    before = cache.update("server", [tool("read")])
    with pytest.raises(ValueError, match="tool limit"):
        cache.update("server", [tool("read"), tool("write")])
    assert cache.get("server").fingerprint == before.fingerprint


def test_catalog_rejects_oversized_description() -> None:
    cache = CatalogCache(max_description_chars=8)
    with pytest.raises(ValueError, match="description"):
        cache.update("server", [tool("read", "x" * 9)])


def test_catalog_rejects_oversized_tool_metadata() -> None:
    cache = CatalogCache(max_tool_bytes=80)
    with pytest.raises(ValueError, match="per-tool"):
        cache.update("server", [tool("read")])


def test_catalog_rejects_total_metadata_budget() -> None:
    cache = CatalogCache(max_catalog_bytes=150)
    with pytest.raises(ValueError, match="metadata limit"):
        cache.update("server", [tool("read"), tool("write")])


def test_catalog_limits_must_be_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        CatalogCache(max_tools=0)



def test_catalog_rejects_deep_schema_before_validation() -> None:
    schema: dict[str, Any] = {"type": "object"}
    current = schema
    for index in range(8):
        child = {"type": "object"}
        current["properties"] = {f"level_{index}": child}
        current = child
    cache = CatalogCache(max_schema_depth=6)
    with pytest.raises(ValueError, match="depth limit"):
        cache.update("server", [{"name": "deep", "inputSchema": schema}])


def test_catalog_rejects_schema_with_too_many_nodes() -> None:
    schema = {
        "type": "object",
        "properties": {f"field_{index}": {"type": "string"} for index in range(20)},
    }
    cache = CatalogCache(max_schema_nodes=10)
    with pytest.raises(ValueError, match="node limit"):
        cache.update("server", [{"name": "wide", "inputSchema": schema}])


def test_catalog_rejects_cyclic_schema_without_recursion() -> None:
    schema: dict[str, Any] = {"type": "object"}
    schema["properties"] = {"self": schema}
    cache = CatalogCache()
    with pytest.raises(ValueError, match="cyclic"):
        cache.update("server", [{"name": "cycle", "inputSchema": schema}])

def test_catalog_accepts_shared_schema_subtrees() -> None:
    shared: dict[str, Any] = {"type": "string"}
    schema = {
        "type": "object",
        "properties": {"first": shared, "second": shared},
        "additionalProperties": False,
    }
    snapshot = CatalogCache().update(
        "server", [{"name": "shared", "inputSchema": schema}]
    )
    assert snapshot.tools[0]["inputSchema"]["properties"]["first"] == shared
    assert snapshot.tools[0]["inputSchema"]["properties"]["second"] == shared

def test_catalog_fingerprint_is_independent_of_server_tool_order() -> None:
    cache = CatalogCache()
    first = cache.update("server", [tool("zeta"), tool("alpha")])
    second = cache.update("server", [tool("alpha"), tool("zeta")])
    assert first.fingerprint == second.fingerprint
    assert [item["name"] for item in second.tools] == ["alpha", "zeta"]


def test_catalog_selection_is_task_scoped_and_returns_defensive_copies() -> None:
    cache = CatalogCache()
    cache.update("server", [tool("read"), tool("write")])
    selected = cache.select("server", {"read"})
    assert [item["name"] for item in selected] == ["read"]
    selected[0]["description"] = "mutated by caller"
    assert cache.select("server", {"read"})[0]["description"] == "safe description"


def test_catalog_invalidation_removes_only_the_requested_server() -> None:
    cache = CatalogCache()
    first = cache.update("first", [tool("read")])
    second = cache.update("second", [tool("lookup")])
    cache.invalidate("first")
    assert cache.get("first") is None
    assert cache.get("second").fingerprint == second.fingerprint
    assert first.server_id == "first"
