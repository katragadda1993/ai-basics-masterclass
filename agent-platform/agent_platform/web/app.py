"""Composable FastAPI application factory for the local approval surface.

Authentication is deliberately delegated to the embedding host. This module
never exposes a login/session-issuance HTTP endpoint.
"""
from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any

from fastapi import FastAPI, Response

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.web.approval_inbox import create_approval_inbox_router
from agent_platform.web.approvals import create_approval_router
from agent_platform.web.sessions import (
    SQLiteSessionStore,
    approval_session_dependency,
    set_session_cookie,
)


def create_app(
    database_path: str | Path,
    *,
    csrf_secret: bytes,
    cookie_secure: bool = True,
    session_ttl_seconds: int = 28_800,
) -> FastAPI:
    """Create the approval UI/API with durable SQLite stores.

    The caller must authenticate operators before calling
    :func:`issue_operator_session`. Use a random deployment-managed CSRF
    secret (at least 32 bytes); do not derive it from a model/API credential.
    """
    if not isinstance(csrf_secret, bytes) or len(csrf_secret) < 32:
        raise ValueError("csrf_secret must contain at least 32 random bytes")
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    sessions = SQLiteSessionStore(str(path), ttl_seconds=session_ttl_seconds)
    approvals = SQLiteApprovalStore(str(path))
    require_session = approval_session_dependency(sessions)

    app = FastAPI(title="Local Agent Platform", version="0.1.0")
    app.state.session_store = sessions
    app.state.approval_store = approvals
    app.state.cookie_secure = cookie_secure

    @app.get("/healthz", tags=["operations"])
    def healthz() -> dict[str, str]:
        """Liveness only: confirms the ASGI process can answer requests."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["operations"])
    def readyz() -> dict[str, str]:
        """Read-only readiness check; never creates a missing database."""
        database_uri = path.resolve().as_uri() + "?mode=ro"
        try:
            with sqlite3.connect(database_uri, uri=True, timeout=1.0) as db:
                rows = {
                    row[0] for row in db.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
                required = {
                    "approvals": {
                        "id", "operator_id", "server_id", "tool_name",
                        "args_hash", "expires", "state", "policy_hash",
                    },
                    "web_sessions": {
                        "token_hash", "operator_id", "created_at", "expires_at",
                    },
                    "approval_events": {
                        "event_id", "ticket_id", "operator_id", "server_id",
                        "tool_name", "decision", "occurred_at",
                    },
                }
                if not set(required).issubset(rows):
                    raise RuntimeError("required database tables are missing")
                for table, expected_columns in required.items():
                    columns = {
                        row[1] for row in db.execute(f'PRAGMA table_info("{table}")')
                    }
                    if not expected_columns.issubset(columns):
                        raise RuntimeError("required database columns are missing")
                integrity = db.execute("PRAGMA quick_check(1)").fetchone()
                if integrity is None or integrity[0] != "ok":
                    raise RuntimeError("database integrity check failed")
                db.execute("SELECT 1").fetchone()
        except (sqlite3.Error, OSError, RuntimeError):
            from fastapi import HTTPException
            raise HTTPException(status_code=503, detail="approval storage unavailable") from None
        return {"status": "ready"}

    app.include_router(create_approval_router(
        approvals, session_dependency=require_session, csrf_secret=csrf_secret,
    ))
    app.include_router(create_approval_inbox_router(
        session_dependency=require_session,
    ))
    return app


def issue_operator_session(
    app: FastAPI,
    response: Response,
    operator_id: str,
) -> None:
    """Issue a browser session only after the host has authenticated the operator."""
    store: Any = getattr(app.state, "session_store", None)
    if not isinstance(store, SQLiteSessionStore):
        raise RuntimeError("application was not created by create_app")
    token = store.create(operator_id)
    set_session_cookie(
        response, token, secure=bool(app.state.cookie_secure),
    )
