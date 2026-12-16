import pytest

from agent_platform.mcp.catalog import CatalogCache


def tool(name="lookup", schema=None):
    return {
        "name": name,
        "description": "Untrusted server description",
        "inputSchema": schema or {"type": "object", "properties": {"query": {"type": "string"}}},
    }


def test_catalog_sorts_tools_and_defaults_unknown_tools_to_write():
    cache = CatalogCache()
    assert cache.update("local", [tool("zeta"), tool("alpha")])
    assert [item["name"] for item in cache.get("local")] == ["alpha", "zeta"]
    assert cache.find("local", "alpha")["_risk"] == "write"


def test_catalog_rejects_duplicate_names_instead_of_ambiguous_dispatch():
    with pytest.raises(ValueError, match="duplicate tool name"):
        CatalogCache().update("local", [tool(), tool()])


@pytest.mark.parametrize(
    "schema",
    [
        [],
        {"type": "object", "properties": {"x": {"type": "not-a-json-schema-type"}}},
        {"type": "string"},
    ],
)
def test_catalog_rejects_invalid_or_non_object_argument_schemas(schema):
    with pytest.raises(ValueError):
        CatalogCache().update("local", [tool(schema=schema)])


def test_catalog_rejects_risk_override_for_nonexistent_tool():
    with pytest.raises(ValueError, match="unknown tools"):
        CatalogCache().update("local", [tool()], risk_overrides={"delete_all": "read"})


def test_catalog_does_not_replace_previous_snapshot_when_update_is_invalid():
    cache = CatalogCache()
    cache.update("local", [tool()])
    with pytest.raises(ValueError):
        cache.update("local", [tool(), tool()])
    assert len(cache.get("local")) == 1
    assert cache.find("local", "lookup") is not None


def test_catalog_cache_invalidates_when_schema_or_risk_changes():
    cache = CatalogCache()
    original = tool()
    assert cache.update("local", [original])
    assert not cache.update("local", [original])
    assert cache.update("local", [original], risk_overrides={"lookup": "read"})
    assert cache.find("local", "lookup")["_risk"] == "read"
