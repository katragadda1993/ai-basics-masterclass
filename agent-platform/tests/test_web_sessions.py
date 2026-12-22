from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from agent_platform.web.sessions import (
    SQLiteSessionStore, approval_session_dependency, clear_session_cookie,
    set_session_cookie,
)


def test_session_cookie_is_opaque_and_persisted_as_digest(tmp_path):
    store = SQLiteSessionStore(str(tmp_path / "sessions.sqlite"))
    token = store.create("operator-a", now=100)
    assert store.resolve(token, now=101).operator_id == "operator-a"
    import sqlite3
    with sqlite3.connect(store.path) as db:
        stored = db.execute("SELECT token_hash FROM web_sessions").fetchone()[0]
    assert token not in stored
    assert len(stored) == 64


def test_expired_and_revoked_sessions_fail_closed(tmp_path):
    store = SQLiteSessionStore(str(tmp_path / "sessions.sqlite"), ttl_seconds=60)
    token = store.create("operator-a", now=100)
    assert store.resolve(token, now=160) is None
    assert store.revoke(token)
    assert store.resolve(token, now=101) is None
    assert not store.revoke(token)


def test_cookie_flags_and_auth_dependency(tmp_path):
    store = SQLiteSessionStore(str(tmp_path / "sessions.sqlite"))
    token = store.create("operator-a")
    app = FastAPI()
    dependency = approval_session_dependency(store)

    @app.get("/private")
    def private(session=__import__("fastapi").Depends(dependency)):
        return {"operator": session.operator_id}

    @app.post("/cookie")
    def cookie(response: Response):
        set_session_cookie(response, token)
        return {"ok": True}

    @app.delete("/cookie")
    def clear(response: Response):
        clear_session_cookie(response)
        return {"ok": True}

    client = TestClient(app, base_url="https://testserver")
    assert client.get("/private").status_code == 401
    client.post("/cookie")
    assert client.cookies.get("agent_session") == token
    assert client.get("/private").json() == {"operator": "operator-a"}
    client.delete("/cookie")
    assert client.get("/private").status_code == 401


def test_session_input_validation(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        SQLiteSessionStore(str(tmp_path / "db"), ttl_seconds=True)
    store = SQLiteSessionStore(str(tmp_path / "db"))
    with pytest.raises(ValueError):
        store.create("")
    assert store.resolve("short") is None
