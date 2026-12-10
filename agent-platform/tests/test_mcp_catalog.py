from pytest import raises

from agent_platform.mcp.catalog import CatalogCache


def tool(name: str, description: str = "untrusted metadata") -> dict:
    return {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    }


def test_catalog_is_sorted_and_fingerprinted_deterministically() -> None:
    cache = CatalogCache()
    first = cache.update("srv", [tool("z"), tool("a")])
    second = cache.update("srv", [tool("a"), tool("z")])
    assert first.fingerprint == second.fingerprint
    assert [item["name"] for item in second.tools] == ["a", "z"]


def test_changed_capabilities_replace_old_snapshot() -> None:
    cache = CatalogCache()
    before = cache.update("srv", [tool("read")])
    after = cache.update("srv", [tool("read"), tool("write")])
    assert before.fingerprint != after.fingerprint
    assert [item["name"] for item in cache.get("srv").tools] == ["read", "write"]


def test_task_scoped_selection_returns_only_requested_schemas() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read"), tool("write"), tool("search")])
    assert [item["name"] for item in cache.select("srv", {"read"})] == ["read"]


def test_unknown_tool_and_missing_schema_are_rejected() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read")])
    with raises(ValueError, match="Unknown MCP tools"):
        cache.select("srv", {"admin"})
    with raises(ValueError, match="inputSchema"):
        cache.update("other", [{"name": "bad"}])


def test_invalid_json_schema_is_rejected() -> None:
    cache = CatalogCache()
    invalid = {"name": "bad", "inputSchema": {"type": "not-a-json-schema-type"}}
    with raises(ValueError, match="invalid JSON Schema"):
        cache.update("srv", [invalid])


def test_argument_validation_checks_required_types_and_extra_fields() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read")])
    cache.validate_arguments("srv", "read", {"path": "/workspace/file.txt"})
    with raises(ValueError, match="required property"):
        cache.validate_arguments("srv", "read", {})
    with raises(ValueError, match="not of type"):
        cache.validate_arguments("srv", "read", {"path": 42})
    with raises(ValueError, match="Additional properties"):
        cache.validate_arguments("srv", "read", {"path": "x", "admin": True})


def test_cached_metadata_is_defensively_copied() -> None:
    cache = CatalogCache()
    original = tool("read")
    cache.update("srv", [original])
    original["inputSchema"]["properties"]["path"]["type"] = "integer"
    selected = cache.select("srv", {"read"})
    selected[0]["inputSchema"]["properties"]["path"]["type"] = "boolean"
    assert cache.select("srv", {"read"})[0]["inputSchema"]["properties"]["path"]["type"] == "string"


def test_server_catalog_can_be_invalidated() -> None:
    cache = CatalogCache()
    cache.update("srv", [tool("read")])
    cache.invalidate("srv")
    assert cache.get("srv") is None
