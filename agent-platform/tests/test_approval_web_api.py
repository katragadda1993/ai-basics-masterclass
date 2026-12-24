from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.web.approvals import ApprovalSession, create_approval_router


SECRET = b"test-only-csrf-secret-that-is-at-least-32-bytes"


def _app(tmp_path, operator="alice", session_id="browser-session-a"):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"))

    def session_dependency():
        return ApprovalSession(session_id=session_id, operator_id=operator)

    app = FastAPI()
    app.include_router(create_approval_router(
        store, session_dependency=session_dependency, csrf_secret=SECRET,
    ))
    return TestClient(app), store


def _ticket(store, operator="alice"):
    return store.issue(
        operator_id=operator, server_id="github", tool_name="create_pull_request",
        arguments={"repo": "org/project", "title": "review"},
        policy_hash="policy-v1",
    )


def _csrf(client):
    response = client.get("/api/v1/approvals/csrf")
    assert response.status_code == 200
    return response.json()["token"]


def test_inbox_is_session_operator_scoped_and_hides_arguments(tmp_path):
    alice, store = _app(tmp_path)
    ticket = _ticket(store)
    _ticket(store, operator="bob")

    response = alice.get("/api/v1/approvals")
    assert response.status_code == 200
    payload = response.json()
    assert [item["ticket"] for item in payload["items"]] == [ticket]
    assert payload["items"][0]["tool_name"] == "create_pull_request"
    assert "arguments" not in payload["items"][0]
    assert "args_hash" not in payload["items"][0]


def test_approve_requires_session_bound_csrf_and_records_event(tmp_path):
    client, store = _app(tmp_path)
    ticket = _ticket(store)

    denied = client.post("/api/v1/approvals/approve", json={"ticket": ticket})
    assert denied.status_code == 403
    assert store.list_pending("alice")[0]["ticket"] == ticket

    approved = client.post(
        "/api/v1/approvals/approve", json={"ticket": ticket},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert approved.status_code == 200
    assert approved.json() == {"status": "approved"}
    assert store.list_pending("alice") == []
    events = store.list_events("alice")
    assert len(events) == 1
    assert events[0]["decision"] == "approved"
    assert events[0]["tool_name"] == "create_pull_request"


def test_csrf_token_from_another_session_is_rejected(tmp_path):
    client_a, store = _app(tmp_path, session_id="session-a")
    ticket = _ticket(store)
    csrf_a = _csrf(client_a)
    client_b, _ = _app(tmp_path, session_id="session-b")

    response = client_b.post(
        "/api/v1/approvals/reject", json={"ticket": ticket},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert response.status_code == 403
    assert store.list_pending("alice")[0]["ticket"] == ticket


def test_decision_cannot_be_made_for_another_operator(tmp_path):
    alice, store = _app(tmp_path, operator="alice")
    ticket = _ticket(store, operator="bob")

    response = alice.post(
        "/api/v1/approvals/approve", json={"ticket": ticket},
        headers={"X-CSRF-Token": _csrf(alice)},
    )
    assert response.status_code == 404


def test_decision_body_rejects_extra_fields_and_invalid_secret(tmp_path):
    client, store = _app(tmp_path)
    ticket = _ticket(store)
    response = client.post(
        "/api/v1/approvals/approve",
        json={"ticket": ticket, "operator_id": "bob"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert response.status_code == 422
    assert store.list_pending("alice")[0]["ticket"] == ticket


def test_csrf_secret_must_be_strong(tmp_path):
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite"))

    def session_dependency():
        return ApprovalSession(session_id="s", operator_id="alice")

    try:
        create_approval_router(store, session_dependency=session_dependency, csrf_secret=b"short")
    except ValueError as exc:
        assert "32 random bytes" in str(exc)
    else:
        raise AssertionError("weak CSRF secret unexpectedly accepted")


def test_approval_pagination_cursor_is_opaque_and_operator_bound(tmp_path):
    client, store = _app(tmp_path, operator="alice")
    _ticket(store)
    _ticket(store)
    first = client.get("/api/v1/approvals?limit=1")
    assert first.status_code == 200
    cursor = first.json()["next"]
    assert isinstance(cursor, str) and cursor.count(".") == 1

    second = client.get("/api/v1/approvals", params={"limit": 1, "cursor": cursor})
    assert second.status_code == 200
    assert len(second.json()["items"]) == 1
    assert second.json()["items"][0]["ticket"] != first.json()["items"][0]["ticket"]


def test_approval_pagination_rejects_tampered_and_cross_operator_cursor(tmp_path):
    alice, store = _app(tmp_path, operator="alice")
    _ticket(store)
    _ticket(store)
    cursor = alice.get("/api/v1/approvals?limit=1").json()["next"]

    body, signature = cursor.split(".", 1)
    tampered = alice.get("/api/v1/approvals", params={"limit": 1, "cursor": body + "." + signature[:-1] + ("A" if signature[-1] != "A" else "B")})
    assert tampered.status_code == 400

    app = FastAPI()
    def bob_session():
        return ApprovalSession(session_id="bob-session", operator_id="bob")
    app.include_router(create_approval_router(
        store, session_dependency=bob_session, csrf_secret=SECRET,
    ))
    bob = TestClient(app)
    replay = bob.get("/api/v1/approvals", params={"limit": 1, "cursor": cursor})
    assert replay.status_code == 400


def test_approval_pagination_rejects_noncanonical_base64_cursor(tmp_path):
    client, store = _app(tmp_path)
    _ticket(store)
    _ticket(store)
    cursor = client.get("/api/v1/approvals?limit=1").json()["next"]
    body, signature = cursor.split(".", 1)
    response = client.get(
        "/api/v1/approvals",
        params={"limit": 1, "cursor": body + "." + signature + "="},
    )
    assert response.status_code == 400
