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


@pytest.mark.parametrize(
    "reference",
    [
        "https://attacker.example/schema.json",
        "http://127.0.0.1:8080/private-schema",
        "file:///etc/passwd",
    ],
)
@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
def test_catalog_rejects_external_schema_references(reference, keyword):
    schema = {
        "type": "object",
        "properties": {"query": {keyword: reference}},
    }
    with pytest.raises(ValueError, match="external schema reference"):
        CatalogCache().update("untrusted-server", [tool(schema=schema)])


def test_catalog_allows_in_document_schema_references():
    schema = {
        "type": "object",
        "$defs": {"query": {"type": "string"}},
        "properties": {"query": {"$ref": "#/$defs/query"}},
    }
    cache = CatalogCache()
    assert cache.update("local", [tool(schema=schema)])
    assert cache.validate_arguments("local", "lookup", {"query": "safe"}) == {"query": "safe"}


def test_catalog_rejects_schema_identifiers_that_enable_external_resolution():
    schema = {
        "$id": "https://attacker.example/schema.json",
        "type": "object",
        "properties": {"query": {"type": "string"}},
    }
    with pytest.raises(ValueError, match="external schema identifiers"):
        CatalogCache().update("untrusted-server", [tool(schema=schema)])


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



def test_catalog_rejects_excessively_deep_schema_before_jsonschema_validation():
    schema = {"type": "object"}
    cursor = schema
    for _ in range(70):
        child = {"type": "object"}
        cursor["properties"] = {"nested": child}
        cursor = child

    with pytest.raises(ValueError, match="maximum nesting depth"):
        CatalogCache().update("untrusted-server", [tool(schema=schema)])


def test_catalog_rejects_oversized_schema_before_schema_validation():
    schema = {
        "type": "object",
        "description": "x" * 140_000,
        "properties": {"query": {"type": "string"}},
    }
    with pytest.raises(ValueError, match="per-tool size limit"):
        CatalogCache().update("untrusted-server", [tool(schema=schema)])


def test_catalog_rejects_non_json_schema_values_without_recursion_error():
    schema = {"type": "object", "properties": {"query": {"type": "string"}}}
    schema["unexpected"] = object()
    with pytest.raises(ValueError, match="not a bounded JSON value"):
        CatalogCache().update("untrusted-server", [tool(schema=schema)])


@pytest.mark.parametrize(
    "reference",
    [
        "https://attacker.example/schema.json",
        "http://127.0.0.1:8080/private-schema",
        "file:///etc/passwd",
    ],
)
def test_external_schema_reference_rejection_happens_without_io(monkeypatch, reference):
    """A hostile catalog must be rejected before any network or file resolver runs."""
    import builtins
    import socket
    import urllib.request

    def forbidden_io(*args, **kwargs):
        raise AssertionError("schema validation attempted external I/O")

    monkeypatch.setattr(urllib.request, "urlopen", forbidden_io)
    monkeypatch.setattr(socket, "create_connection", forbidden_io)
    monkeypatch.setattr(builtins, "open", forbidden_io)

    schema = {
        "type": "object",
        "properties": {"payload": {"$ref": reference}},
    }
    with pytest.raises(ValueError, match="external schema reference"):
        CatalogCache().update("hostile-server", [tool(schema=schema)])
