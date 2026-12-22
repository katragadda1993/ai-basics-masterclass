"""Opaque server-side browser sessions for embedding applications.

Call create() only after an upstream login/MFA flow has authenticated the user.
Only a SHA-256 digest of the bearer cookie is persisted.
"""
from __future__ import annotations

import hashlib
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Callable

from fastapi import HTTPException, Request, Response

from agent_platform.web.approvals import ApprovalSession


class SQLiteSessionStore:
    def __init__(self, path: str, *, ttl_seconds: int = 28_800) -> None:
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 60 <= ttl_seconds <= 86_400:
            raise ValueError("ttl_seconds must be an integer in [60, 86400]")
        self.path = str(path)
        self.ttl_seconds = ttl_seconds
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                "CREATE TABLE IF NOT EXISTS web_sessions ("
                "token_hash TEXT PRIMARY KEY, operator_id TEXT NOT NULL, "
                "created_at REAL NOT NULL, expires_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_web_sessions_expiry "
                "ON web_sessions(expires_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _now(now: float | None) -> float:
        stamp = time.time() if now is None else now
        if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not 0 <= stamp < float("inf"):
            raise ValueError("now must be a finite non-negative timestamp")
        return float(stamp)

    @staticmethod
    def _digest(token: str) -> str:
        if not isinstance(token, str) or not 40 <= len(token) <= 128:
            raise ValueError("invalid session token")
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    def create(self, operator_id: str, *, now: float | None = None) -> str:
        if not isinstance(operator_id, str) or not operator_id.strip() or len(operator_id) > 256:
            raise ValueError("operator_id must be a non-empty string of at most 256 characters")
        stamp = self._now(now)
        token = secrets.token_urlsafe(48)
        digest = self._digest(token)
        with self._connect() as db:
            db.execute(
                "INSERT INTO web_sessions(token_hash,operator_id,created_at,expires_at) "
                "VALUES(?,?,?,?)",
                (digest, operator_id, stamp, stamp + self.ttl_seconds),
            )
        return token

    def resolve(self, token: str | None, *, now: float | None = None) -> ApprovalSession | None:
        if not isinstance(token, str):
            return None
        try:
            digest = self._digest(token)
            stamp = self._now(now)
        except (ValueError, UnicodeEncodeError):
            return None
        with self._connect() as db:
            row = db.execute(
                "SELECT operator_id,expires_at FROM web_sessions "
                "WHERE token_hash=? AND expires_at>?",
                (digest, stamp),
            ).fetchone()
        if row is None:
            return None
        return ApprovalSession(session_id=digest, operator_id=row["operator_id"])

    def revoke(self, token: str) -> bool:
        digest = self._digest(token)
        with self._connect() as db:
            cursor = db.execute("DELETE FROM web_sessions WHERE token_hash=?", (digest,))
        return cursor.rowcount == 1

    def revoke_expired(self, *, now: float | None = None) -> int:
        stamp = self._now(now)
        with self._connect() as db:
            cursor = db.execute("DELETE FROM web_sessions WHERE expires_at<=?", (stamp,))
        return cursor.rowcount


def approval_session_dependency(
    store: SQLiteSessionStore, *, cookie_name: str = "agent_session",
) -> Callable[[Request], ApprovalSession]:
    if not cookie_name or not cookie_name.replace("_", "").isalnum():
        raise ValueError("invalid cookie name")

    def current_session(request: Request) -> ApprovalSession:
        session = store.resolve(request.cookies.get(cookie_name))
        if session is None:
            raise HTTPException(status_code=401, detail="authentication required")
        return session

    return current_session


def set_session_cookie(
    response: Response, token: str, *, max_age: int = 28_800,
    cookie_name: str = "agent_session", secure: bool = True,
) -> None:
    # Call only after the host application has authenticated the operator.
    SQLiteSessionStore._digest(token)
    if isinstance(max_age, bool) or not isinstance(max_age, int) or not 60 <= max_age <= 86_400:
        raise ValueError("max_age must be an integer in [60, 86400]")
    response.set_cookie(
        cookie_name, token, max_age=max_age, httponly=True, secure=secure,
        samesite="strict", path="/",
    )


def clear_session_cookie(
    response: Response, *, cookie_name: str = "agent_session", secure: bool = True,
) -> None:
    response.delete_cookie(cookie_name, path="/", httponly=True, secure=secure, samesite="strict")
