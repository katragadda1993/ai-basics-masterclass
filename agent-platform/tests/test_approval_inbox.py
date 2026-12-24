import re

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent_platform.web.approvals import ApprovalSession
from agent_platform.web.approval_inbox import create_approval_inbox_router


def test_approval_inbox_requires_authenticated_session():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "Pending approvals" in response.text
    assert 'textContent=String(text)' in response.text
    assert "innerHTML" not in response.text

    csp = response.headers["content-security-policy"]
    nonce_match = re.search(r"script-src 'nonce-([^']+)'", csp)
    assert nonce_match is not None
    nonce = nonce_match.group(1)
    assert f'<script nonce="{nonce}">' in response.text
    assert "'unsafe-inline'" not in csp.split("script-src ", 1)[1].split(";", 1)[0]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_approval_inbox_uses_a_fresh_nonce_per_response():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    client = TestClient(app)
    first = client.get("/approvals")
    second = client.get("/approvals")
    assert first.headers["content-security-policy"] != second.headers["content-security-policy"]


def test_approval_inbox_fails_closed_without_session():
    from fastapi import HTTPException

    app = FastAPI()

    def require_session():
        raise HTTPException(status_code=401, detail="authentication required")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    assert TestClient(app).get("/approvals").status_code == 401


def test_approval_inbox_supports_keyset_pagination_without_offset():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    assert response.status_code == 200
    assert "let nextCursor=null" in response.text
    assert 'query.set("after_expires"' in response.text
    assert 'query.set("after_ticket"' in response.text
    assert 'node("button","Load more approvals")' in response.text
    assert "URLSearchParams({limit:\"100\"})" in response.text


def test_approval_inbox_preserves_loaded_items_when_next_page_fails():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    assert response.status_code == 200
    # A failed next-page request must leave already-rendered approvals intact
    # and make the same cursor retryable; initial-load failures may clear the page.
    assert "if(more){if(moreButton)moreButton.disabled=false;}" in response.text
    assert "else{nextCursor=null;root.replaceChildren();}" in response.text
    assert "if(moreButton)moreButton.disabled=true;" in response.text


def test_approval_inbox_ignores_stale_responses_after_refresh_or_newer_page_load():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    assert response.status_code == 200
    # A newer load invalidates an older in-flight response. This prevents a
    # delayed page request from appending stale approvals after a manual refresh.
    assert "let loadGeneration=0" in response.text
    assert "const generation=++loadGeneration" in response.text
    assert "if(generation!==loadGeneration)return;" in response.text
    assert response.text.count("if(generation!==loadGeneration)return;") == 2
