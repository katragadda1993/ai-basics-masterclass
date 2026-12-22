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
        policy_hash="policy-v1", now=10,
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


def test_keyset_pages_do_not_shift_when_earlier_approval_arrives(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"), ttl_seconds=600)
    first = store.issue("operator-a", "server", "tool_a", {}, policy_hash="p", now=100)
    second = store.issue("operator-a", "server", "tool_b", {}, policy_hash="p", now=101)
    third = store.issue("operator-a", "server", "tool_c", {}, policy_hash="p", now=102)

    page_one = store.list_pending("operator-a", now=100, limit=1)
    assert page_one[0]["ticket"] == first
    cursor = page_one[-1]
    # A new item before the cursor must not shift or duplicate the next page.
    store.issue("operator-a", "server", "tool_new", {}, policy_hash="p", now=99)
    page_two = store.list_pending(
        "operator-a", now=100, limit=2,
        after_expires=cursor["expires"], after_ticket=cursor["ticket"],
    )
    assert [item["ticket"] for item in page_two] == [second, third]


def test_keyset_cursor_requires_both_fields_and_valid_values(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"))
    with pytest.raises(ValueError, match="provided together"):
        store.list_pending("operator-a", after_expires=1)
    with pytest.raises(ValueError, match="provided together"):
        store.list_pending("operator-a", after_ticket="ticket")
    with pytest.raises(ValueError, match="finite timestamp"):
        store.list_pending("operator-a", after_expires=float("inf"), after_ticket="ticket")
    with pytest.raises(ValueError, match="after_ticket"):
        store.list_pending("operator-a", after_expires=1, after_ticket="")


def test_pending_inbox_query_uses_operator_expiry_index(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"))
    with store._connect() as db:
        plan = db.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM approvals "
            "WHERE operator_id=? AND state='pending' AND expires>? "
            "ORDER BY expires ASC, id ASC LIMIT ?",
            ("operator-a", 0, 50),
        ).fetchall()
    details = " ".join(row["detail"] for row in plan)
    assert "idx_approvals_inbox" in details


@pytest.mark.parametrize("arguments", [
    [],
    "not-an-object",
    {1: "integer key"},
    {"nested": {False: "boolean key"}},
    {"bad": float("nan")},
])
def test_approval_store_rejects_non_json_or_ambiguous_arguments(tmp_path, arguments):
    store = SQLiteApprovalStore(str(tmp_path / "invalid-args.sqlite"))
    with pytest.raises(ValueError, match="approval"):
        store.issue(
            "operator-a", "server-a", "write_tool", arguments,
            policy_hash="policy-v1", now=10,
        )


def test_approval_store_rejects_deep_and_oversized_arguments(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "bounded-args.sqlite"))
    deep = {}
    cursor = deep
    for _ in range(66):
        cursor["nested"] = {}
        cursor = cursor["nested"]
    with pytest.raises(ValueError, match="nesting depth"):
        store.issue(
            "operator-a", "server-a", "write_tool", deep,
            policy_hash="policy-v1", now=10,
        )
    with pytest.raises(ValueError, match="256 KiB"):
        store.issue(
            "operator-a", "server-a", "write_tool", {"payload": "x" * 262_145},
            policy_hash="policy-v1", now=10,
        )

def test_approval_decisions_are_durably_audited_and_operator_scoped(tmp_path):
    path = tmp_path / "audit.sqlite"
    store = SQLiteApprovalStore(str(path), ttl_seconds=60)
    approved = store.issue(
        "operator-a", "github", "create_pull_request",
        {"repo": "org/project", "title": "proposal"},
        policy_hash="policy-v1", now=100,
    )
    rejected = store.issue(
        "operator-a", "messaging", "send_message",
        {"recipient": "team", "body": "hello"},
        policy_hash="policy-v1", now=100,
    )
    other = store.issue(
        "operator-b", "github", "merge_pull_request", {"number": 7},
        policy_hash="policy-v1", now=100,
    )

    assert store.approve(approved, "operator-a", now=101)
    assert not store.approve(approved, "operator-a", now=102)
    assert store.reject(rejected, "operator-a", now=103)
    assert store.approve(other, "operator-b", now=104)

    restarted = SQLiteApprovalStore(str(path))
    events = restarted.list_events("operator-a", limit=10)
    assert [event["decision"] for event in events] == ["rejected", "approved"]
    assert {event["operator_id"] for event in events} == {"operator-a"}
    assert {event["ticket"] for event in events} == {approved, rejected}
    assert all("arguments" not in event and "args_hash" not in event for event in events)
    assert restarted.list_events("operator-b")[0]["ticket"] == other


def test_approval_audit_pagination_and_bounds(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "audit-pages.sqlite"), ttl_seconds=60)
    tickets = [
        store.issue("operator-a", "server", f"tool_{i}", {},
                    policy_hash="policy-v1", now=100)
        for i in range(3)
    ]
    for index, ticket in enumerate(tickets):
        assert store.approve(ticket, "operator-a", now=101 + index)

    first = store.list_events("operator-a", limit=2)
    assert len(first) == 2
    older = store.list_events("operator-a", limit=2, before_event_id=first[-1]["event_id"])
    assert len(older) == 1
    assert older[0]["event_id"] < first[-1]["event_id"]
    with pytest.raises(ValueError, match="limit"):
        store.list_events("operator-a", limit=True)
    with pytest.raises(ValueError, match="before_event_id"):
        store.list_events("operator-a", before_event_id=True)
