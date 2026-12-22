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


def test_approval_inbox_fails_closed_without_session():
    from fastapi import HTTPException
    app = FastAPI()
    def require_session():
        raise HTTPException(status_code=401, detail="authentication required")
    app.include_router(create_approval_inbox_router(session_dependency=require_session))
    assert TestClient(app).get("/approvals").status_code == 401
