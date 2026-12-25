from __future__ import annotations

import math

import pytest

from agent_platform.mcp.catalog import CatalogCache


def tool(**overrides):
    row = {
        "name": "read_record",
        "description": "Read one record",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}},
    }
    row.update(overrides)
    return row


def test_rejects_oversized_text_before_json_encoding():
    cache = CatalogCache(max_tool_bytes=4096)
    with pytest.raises(ValueError, match="string-data limit"):
        cache._normalize([tool(description="x" * 5000)])


def test_rejects_deep_input_before_deepcopy():
    nested = "leaf"
    for _ in range(70):
        nested = {"child": nested}
    cache = CatalogCache()
    with pytest.raises(ValueError, match="nesting depth"):
        cache._normalize([tool(inputSchema={"type": "object", "examples": [nested]})])


def test_rejects_node_exhaustion_before_copy():
    cache = CatalogCache()
    with pytest.raises(ValueError, match="node count"):
        cache._normalize([tool(inputSchema={"type": "object", "examples": list(range(20_100))})])


def test_rejects_cyclic_python_fixture_without_recursing():
    cyclic = tool()
    cyclic["metadata"] = cyclic
    cache = CatalogCache()
    with pytest.raises(ValueError, match="node count"):
        cache._normalize([cyclic])


def test_rejects_non_finite_numbers_before_schema_validation():
    cache = CatalogCache()
    with pytest.raises(ValueError, match="non-finite"):
        cache._normalize([tool(metadata={"score": math.nan})])
