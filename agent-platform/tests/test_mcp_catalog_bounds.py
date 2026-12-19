import pytest

from agent_platform.mcp.catalog import CatalogCache


def tool(name: str, description: str = "read data") -> dict:
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "properties": {}},
    }


def test_catalog_is_deterministic_and_invalidates_on_schema_change():
    cache = CatalogCache()
    assert cache.update("server-a", [tool("z"), tool("a")]) is True
    first = cache.fingerprint("server-a")
    assert cache.update("server-a", [tool("a"), tool("z")]) is False
    assert cache.fingerprint("server-a") == first
    assert cache.update("server-a", [tool("a"), tool("z", "changed")]) is True
    assert cache.fingerprint("server-a") != first


def test_catalog_enforces_tool_count_before_storage():
    cache = CatalogCache(max_tools=1)
    with pytest.raises(ValueError, match="tool-count"):
        cache.update("server-a", [tool("one"), tool("two")])
    assert cache.get("server-a") == []


def test_catalog_enforces_per_tool_and_aggregate_byte_limits():
    cache = CatalogCache(max_tool_bytes=100, max_catalog_bytes=1000)
    with pytest.raises(ValueError, match="per-tool"):
        cache.update("server-a", [tool("large", "x" * 500)])

    cache = CatalogCache(max_tool_bytes=1000, max_catalog_bytes=200)
    with pytest.raises(ValueError, match="aggregate"):
        cache.update("server-a", [tool("one", "x" * 80), tool("two", "y" * 80)])


@pytest.mark.parametrize("kwargs", [
    {"max_tools": True},
    {"max_tools": 0},
    {"max_catalog_bytes": -1},
    {"max_tool_bytes": 1.5},
])
def test_catalog_limits_reject_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        CatalogCache(**kwargs)


def test_catalog_rejects_duplicate_names_and_invalid_schemas():
    cache = CatalogCache()
    with pytest.raises(ValueError, match="duplicate"):
        cache.update("server-a", [tool("same"), tool("same")])
    with pytest.raises(ValueError, match="invalid input schema"):
        cache.update("server-a", [{
            "name": "bad",
            "inputSchema": {"type": "not-a-json-schema-type"},
        }])


def test_catalog_reads_are_detached_from_cached_state():
    cache = CatalogCache()
    cache.update("server-a", [tool("read")], risk_overrides={"read": "read"})
    returned = cache.get("server-a")
    returned[0]["name"] = "attacker-mutated"
    assert cache.find("server-a", "read") is not None
    assert cache.find("server-a", "attacker-mutated") is None
