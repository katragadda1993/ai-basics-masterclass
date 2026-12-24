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


def test_pagination_failure_preserves_existing_rows_and_allows_retry():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    script = response.text.split('<script nonce="', 1)[1].split(">", 1)[1].split("</script>", 1)[0]

    assert "if(loading)return;" in script
    assert "loading=true;" in script
    assert "finally{" in script
    assert "if(retryButton)retryButton.disabled=false;" in script
    load_body = script.split("async function load(more=false){", 1)[1]
    assert "catch(error){statusNode.textContent=error.message;}" in load_body
    assert "catch(error){statusNode.textContent=error.message;root.replaceChildren();}" not in load_body


def test_approval_inbox_requests_have_a_deadline_and_release_timer():
    app = FastAPI()

    def require_session():
        return ApprovalSession(session_id="session-digest", operator_id="operator-a")

    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    response = TestClient(app).get("/approvals")
    script = response.text.split('<script nonce="', 1)[1].split(">", 1)[1].split("</script>", 1)[0]

    assert 'new AbortController()' in script
    assert 'setTimeout(()=>controller.abort' in script
    assert '15000' in script
    assert 'signal:controller.signal' in script
    assert 'finally{clearTimeout(timeout);}' in script
    assert 'Approval request timed out after 15 seconds' in script
