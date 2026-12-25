from fastapi.testclient import TestClient
from fastapi import Response

from agent_platform.web.app import create_app, issue_operator_session


def test_factory_health_and_authentication_boundary(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"x" * 32, cookie_secure=False)
    client = TestClient(app)

    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/approvals").status_code == 401
    assert client.get("/api/v1/approvals").status_code == 401
    assert client.get("/api/v1/approvals/csrf").status_code == 401


def test_host_issued_session_can_read_inbox_and_csrf(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"y" * 32, cookie_secure=False)
    client = TestClient(app)

    # Simulates the embedding host calling the helper only after its own login.
    response = Response()
    issue_operator_session(app, response, "operator-1")
    cookie = response.headers["set-cookie"].split(";", 1)[0]
    name, value = cookie.split("=", 1)
    client.cookies.set(name, value)

    assert client.get("/approvals").status_code == 200
    csrf = client.get("/api/v1/approvals/csrf")
    assert csrf.status_code == 200
    assert len(csrf.json()["token"]) == 64


def test_factory_rejects_weak_csrf_secret(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="32 random bytes"):
        create_app(tmp_path / "agent.sqlite3", csrf_secret=b"short")


def test_decision_requires_session_bound_csrf(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"z" * 32, cookie_secure=False)
    client = TestClient(app)
    response = Response()
    issue_operator_session(app, response, "operator-1")
    cookie = response.headers["set-cookie"].split(";", 1)[0]
    name, value = cookie.split("=", 1)
    client.cookies.set(name, value)

    denied = client.post("/api/v1/approvals/approve", json={"ticket": "not-a-ticket"})
    assert denied.status_code == 403

    csrf = client.get("/api/v1/approvals/csrf").json()["token"]
    missing = client.post(
        "/api/v1/approvals/approve",
        json={"ticket": "not-a-ticket"},
        headers={"X-CSRF-Token": csrf},
    )
    assert missing.status_code == 404



def test_readiness_requires_initialized_persistent_storage(tmp_path):
    app = create_app(tmp_path / "agent.sqlite3", csrf_secret=b"r" * 32, cookie_secure=False)
    client = TestClient(app)

    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").json() == {"status": "ready"}


def test_readiness_fails_when_database_is_missing_without_recreating_it(tmp_path):
    database = tmp_path / "agent.sqlite3"
    app = create_app(database, csrf_secret=b"s" * 32, cookie_secure=False)
    client = TestClient(app)

    database.unlink()
    response = client.get("/readyz")

    assert response.status_code == 503
    assert not database.exists()

def test_readiness_fails_when_required_column_is_missing(tmp_path):
    import sqlite3

    database = tmp_path / "agent.sqlite3"
    app = create_app(database, csrf_secret=b"c" * 32, cookie_secure=False)
    client = TestClient(app)

    with sqlite3.connect(database) as db:
        db.execute("ALTER TABLE approvals DROP COLUMN policy_hash")

    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["detail"] == "approval storage unavailable"

