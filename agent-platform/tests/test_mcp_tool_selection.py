from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.tool_selection import select_task_tools


def _catalog() -> CatalogCache:
    catalog = CatalogCache()
    catalog.update("server", [
        {"name": name, "description": f"untrusted description for {name}",
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}
        for name in ("read_file", "search_docs", "delete_record")
    ], risk_overrides={"read_file": "read", "search_docs": "read"})
    return catalog


def test_selection_is_explicit_stable_and_detached():
    catalog = _catalog()
    selected = select_task_tools(catalog, "server", ["search_docs", "read_file"])
    assert [tool["name"] for tool in selected] == ["read_file", "search_docs"]
    selected[0]["inputSchema"]["type"] = "string"
    assert catalog.find("server", "read_file")["inputSchema"]["type"] == "object"


def test_selection_fails_closed_for_unknown_or_empty_allowlist():
    catalog = _catalog()
    with pytest.raises(ValueError, match="non-empty"):
        select_task_tools(catalog, "server", [])
    with pytest.raises(ValueError, match="unknown task tools"):
        select_task_tools(catalog, "server", ["not_discovered"])


def test_selection_rejects_duplicates_and_oversized_context():
    catalog = _catalog()
    with pytest.raises(ValueError, match="duplicate"):
        select_task_tools(catalog, "server", ["read_file", "read_file"])
    with pytest.raises(ValueError, match="configured limit"):
        select_task_tools(catalog, "server", ["read_file", "search_docs"], max_tools=1)


def test_selection_does_not_reclassify_risk_or_authorize_invocation():
    selected = select_task_tools(_catalog(), "server", ["delete_record"])
    assert selected[0]["_risk"] == "consequential"
