from agent_platform.mcp.catalog import CatalogCache


def tool(name: str, description: str = "untrusted metadata") -> dict:
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": {}}}


def test_catalog_is_sorted_and_fingerprinted_deterministically() -> None:
    cache = CatalogCache()
    first = cache.update("srv", [tool("z"), tool("a")])
    second = cache.update("srv", [tool("a"), tool("z")])
    assert first.fingerprint == second.fingerprint
    assert [item["name"] for item in second.tools] == ["a", "z"]


def test_changed_capabilities_invalidate_old_snapshot_by_replacement() -> None:
    cache = CatalogCache()
    before = cache.update("srv", [tool("read")])
    after = cache.update("srv", [tool("read"), tool("write")])
    assert before.fingerprint != after.fingerprint
    assert [item["name"] for item in cache.get("srv").tools] == ["read", "write"]


def test_task_scoped_selection_never_returns_unrequested_schemas() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read"), tool("write"), tool("search")])
    selected = cache.select("srv", {"read"})
    assert [item["name"] for item in selected] == ["read"]


def test_unknown_tool_and_invalid_schema_are_rejected() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read")])
    try:
        cache.select("srv", {"admin"})
    except ValueError:
        pass
    else:
        raise AssertionError("unknown tool must not be selected")
    try:
        cache.update("other", [{"name": "bad"}])
    except ValueError:
        pass
    else:
        raise AssertionError("missing input schema must be rejected")


def test_server_catalog_can_be_explicitly_invalidated() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read")])
    cache.invalidate("srv")
    assert cache.get("srv") is None
