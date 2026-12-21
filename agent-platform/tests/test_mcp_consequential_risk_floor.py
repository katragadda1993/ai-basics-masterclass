from __future__ import annotations

import pytest

from agent_platform.mcp.catalog import CatalogCache


@pytest.mark.parametrize(
    "name",
    [
        "create_pull_request",
        "merge_pull_request",
        "publish_release",
        "deploy_service",
        "delete_repository",
        "send_message",
        "grant_permission",
        "purchase_item",
        "push_changes",
    ],
)
def test_high_impact_tool_names_cannot_be_downgraded_to_read(name: str) -> None:
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{"name": name, "inputSchema": {"type": "object", "properties": {}}}],
        risk_overrides={name: "read"},
    )

    assert catalog.find("remote", name)["_risk"] == "consequential"


def test_high_impact_tools_default_to_consequential_even_without_override() -> None:
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{"name": "merge_pull_request", "inputSchema": {"type": "object"}}],
    )

    assert catalog.find("remote", "merge_pull_request")["_risk"] == "consequential"


def test_operator_can_raise_but_not_lower_consequential_risk() -> None:
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [
            {"name": "read_status", "inputSchema": {"type": "object"}},
            {"name": "update_record", "inputSchema": {"type": "object"}},
        ],
        risk_overrides={
            "read_status": "consequential",
            "update_record": "write",
        },
    )

    assert catalog.find("remote", "read_status")["_risk"] == "consequential"
    assert catalog.find("remote", "update_record")["_risk"] == "write"


def test_unknown_tool_remains_write_by_default() -> None:
    catalog = CatalogCache()
    catalog.update(
        "remote",
        [{"name": "custom_operation", "inputSchema": {"type": "object"}}],
    )

    assert catalog.find("remote", "custom_operation")["_risk"] == "write"
