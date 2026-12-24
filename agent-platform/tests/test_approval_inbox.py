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



def test_approval_inbox_guards_concurrent_pagination_and_preserves_loaded_cards():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    assert response.status_code == 200
    assert "let loading=false" in response.text
    assert "if(loading)return" in response.text
    assert 'if(retryButton)retryButton.disabled=false' in response.text
    assert "if(!more)root.replaceChildren()" in response.text
    assert "if(moreButton)moreButton.disabled=true" in response.text


def test_approval_inbox_serializes_decisions_for_each_ticket():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    assert response.status_code == 200
    assert "let decisionPending=false" in response.text
    assert "if(decisionPending)return" in response.text
    assert "for(const control of decisionButtons)control.disabled=true" in response.text
    assert "for(const control of decisionButtons)control.disabled=false" in response.text
    assert "card.remove()" in response.text
