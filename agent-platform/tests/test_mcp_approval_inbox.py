"""Tests for the operator-scoped MCP approval inbox query."""
import pytest

from agent_platform.mcp.approval_store import SQLiteApprovalStore


def test_pending_inbox_is_operator_scoped_and_excludes_expired_or_decided(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=60)
    args = {"record_id": "r-17", "operation": "publish"}
    ticket_a = store.issue(
        "operator-a", "server-a", "publish_record", args,
        policy_hash="policy-v1", now=100,
    )
    store.issue(
        "operator-b", "server-b", "delete_record", {"id": "r-18"},
        policy_hash="policy-v1", now=100,
    )
    expired = store.issue(
        "operator-a", "server-a", "send_message", {"to": "team"},
        policy_hash="policy-v1", now=10,
    )
    assert store.reject(expired, "operator-a", now=11)
    store.issue(
        "operator-a", "server-a", "expired_record", {},
        policy_hash="policy-v1", now=100,
    )

    inbox = store.list_pending("operator-a", now=120)
    assert inbox == [{
        "ticket": ticket_a,
        "operator_id": "operator-a",
        "server_id": "server-a",
        "tool_name": "publish_record",
        "expires": 160.0,
        "state": "pending",
    }]
    assert store.list_pending("operator-b", now=120)[0]["operator_id"] == "operator-b"
    # No raw arguments or argument hashes are exposed by the inbox projection.
    assert "arguments" not in inbox[0]
    assert "args_hash" not in inbox[0]


def test_pending_inbox_rejects_blank_identity_and_invalid_clock(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"))
    with pytest.raises(ValueError, match="operator_id"):
        store.list_pending(" ")
    with pytest.raises(ValueError, match="finite timestamp"):
        store.list_pending("operator-a", now=float("nan"))


def test_pending_inbox_is_bounded_and_orders_by_expiry(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=60)
    tickets = [
        store.issue("operator-a", "server-a", f"tool_{i}", {},
                    policy_hash="policy-v1", now=100 + i)
        for i in range(4)
    ]

    page = store.list_pending("operator-a", now=100, limit=2)
    assert [item["ticket"] for item in page] == tickets[:2]
    assert len(store.list_pending("operator-a", now=100, limit=4)) == 4


@pytest.mark.parametrize("limit", [0, -1, 501, True, 1.5, "10"])
def test_pending_inbox_rejects_invalid_page_limit(tmp_path, limit):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"))
    with pytest.raises(ValueError, match="limit"):
        store.list_pending("operator-a", limit=limit)
