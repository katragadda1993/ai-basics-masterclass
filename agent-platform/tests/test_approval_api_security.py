import time

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.web.approvals import ApprovalSession, create_approval_router


def _app(tmp_path, *, operator_id="operator-a", store=None):
    store = store or SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    secret = b"test-only-csrf-secret-that-is-at-least-32-bytes"
    session = ApprovalSession(
        session_id=f"session-{operator_id}", operator_id=operator_id,
    )
    app = FastAPI()
    app.include_router(
        create_approval_router(
            store, session_dependency=lambda: session, csrf_secret=secret,
        )
    )
    return TestClient(app), store


def test_approval_api_requires_session_bound_csrf_and_hides_arguments(tmp_path):
    client, store = _app(tmp_path)
    ticket = store.issue(
        "operator-a", "github", "create_issue",
        {"title": "private title", "body": "private body"},
        policy_hash="policy-v1", now=time.time(),
    )

    listed = client.get("/api/v1/approvals")
    assert listed.status_code == 200
    assert listed.json()["items"][0]["ticket"] == ticket
    assert "args" not in listed.json()["items"][0]
    assert "private body" not in listed.text

    denied = client.post("/api/v1/approvals/approve", json={"ticket": ticket})
    assert denied.status_code == 403

    csrf = client.get("/api/v1/approvals/csrf").json()["token"]
    denied = client.post(
        "/api/v1/approvals/approve",
        json={"ticket": ticket},
        headers={"X-CSRF-Token": "0" * 64},
    )
    assert denied.status_code == 403

    approved = client.post(
        "/api/v1/approvals/approve",
        json={"ticket": ticket},
        headers={"X-CSRF-Token": csrf},
    )
    assert approved.status_code == 200
    assert approved.json() == {"status": "approved"}
    events = client.get("/api/v1/approvals/events").json()["items"]
    assert len(events) == 1
    assert events[0]["decision"] == "approved"
    assert "private body" not in str(events)


def test_approval_api_scopes_ticket_to_authenticated_operator(tmp_path):
    # Both clients share the same database: this proves the operator predicate,
    # rather than accidentally passing because the second store is empty.
    shared_store = SQLiteApprovalStore(str(tmp_path / "shared-approvals.sqlite3"))
    owner, store = _app(tmp_path, operator_id="operator-a", store=shared_store)
    ticket = store.issue(
        "operator-a", "github", "create_issue",
        {"title": "restricted"}, policy_hash="policy-v1", now=time.time(),
    )
    other, _ = _app(tmp_path, operator_id="operator-b", store=shared_store)

    assert other.get("/api/v1/approvals").json()["items"] == []
    csrf = other.get("/api/v1/approvals/csrf").json()["token"]
    response = other.post(
        "/api/v1/approvals/approve",
        json={"ticket": ticket},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 404
    assert owner.get("/api/v1/approvals").json()["items"][0]["ticket"] == ticket
