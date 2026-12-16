"""Operator-bound, one-use approval tickets for consequential tool dispatch.

Authentication is deliberately external: callers must derive operator_id from
an authenticated session, never from model output or an untrusted request body.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class ApprovalDenied(PermissionError):
    """A ticket is absent, expired, mismatched, or already consumed."""


def _canonical_digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class AuthenticatedApprovalStore:
    """Persist only token hashes; atomically consume exact-action approvals."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS authenticated_approvals (
                token_hash TEXT PRIMARY KEY,
                operator_id TEXT NOT NULL,
                server_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                arguments_hash TEXT NOT NULL,
                expires_at REAL NOT NULL,
                consumed_at REAL
            )""")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA busy_timeout=10000")
            db.execute("PRAGMA journal_mode=WAL")
            yield db
        finally:
            db.close()

    def issue(self, *, operator_id: str, server_id: str, tool_name: str,
              arguments: Any, ttl_seconds: int = 300,
              now: float | None = None) -> str:
        if not all(isinstance(x, str) and x.strip()
                   for x in (operator_id, server_id, tool_name)):
            raise ValueError("operator_id, server_id and tool_name are required")
        if not 1 <= ttl_seconds <= 3600:
            raise ValueError("ttl_seconds must be between 1 and 3600")
        stamp = time.time() if now is None else now
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute(
                "INSERT INTO authenticated_approvals VALUES(?,?,?,?,?,?,NULL)",
                (token_hash, operator_id, server_id, tool_name,
                 _canonical_digest(arguments), stamp + ttl_seconds),
            )
        return token

    def consume(self, token: str, *, operator_id: str, server_id: str,
                tool_name: str, arguments: Any,
                now: float | None = None) -> None:
        if not token or not all(isinstance(x, str) and x.strip()
                                for x in (operator_id, server_id, tool_name)):
            raise ApprovalDenied("approval denied")
        stamp = time.time() if now is None else now
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        args_hash = _canonical_digest(arguments)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT operator_id, server_id, tool_name, arguments_hash,
                          expires_at, consumed_at
                   FROM authenticated_approvals WHERE token_hash=?""",
                (token_hash,),
            ).fetchone()
            valid = row is not None and row[5] is None and row[4] > stamp
            if valid:
                valid = all((
                    hmac.compare_digest(row[0], operator_id),
                    hmac.compare_digest(row[1], server_id),
                    hmac.compare_digest(row[2], tool_name),
                    hmac.compare_digest(row[3], args_hash),
                ))
            if not valid:
                db.rollback()
                raise ApprovalDenied("approval denied")
            updated = db.execute(
                """UPDATE authenticated_approvals SET consumed_at=?
                   WHERE token_hash=? AND consumed_at IS NULL""",
                (stamp, token_hash),
            ).rowcount
            if updated != 1:
                db.rollback()
                raise ApprovalDenied("approval denied")
            db.commit()
