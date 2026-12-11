from __future__ import annotations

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
