"""Operator-bound, policy-bound, one-use approval tickets for tool dispatch."""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class ApprovalDenied(PermissionError):
    """A ticket is absent, expired, mismatched, or already consumed."""


def _canonical_digest(value: Any) -> str:
    """Hash a bounded JSON object; never serialize arbitrary Python objects."""
    if not isinstance(value, dict):
        raise ValueError("approval arguments must be a JSON object")
    pending: list[tuple[Any, int]] = [(value, 0)]
    visited = 0
    while pending:
        current, depth = pending.pop()
        visited += 1
        if depth > 64:
            raise ValueError("approval arguments exceeded maximum nesting depth")
        if visited > 20_000:
            raise ValueError("approval arguments exceeded maximum node count")
        if isinstance(current, dict):
            if any(not isinstance(key, str) for key in current):
                raise ValueError("approval argument object keys must be strings")
            pending.extend((child, depth + 1) for child in current.values())
        elif isinstance(current, list):
            pending.extend((child, depth + 1) for child in current)
        elif current is None or isinstance(current, (str, bool, int, float)):
            continue
        else:
            raise ValueError("approval arguments must contain only JSON values")
    try:
        raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False)
        encoded = raw.encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("approval arguments are not valid finite JSON") from exc
    if len(encoded) > 262_144:
        raise ValueError("approval arguments exceeded the 256 KiB limit")
    return hashlib.sha256(encoded).hexdigest()


def _timestamp(now: float | None) -> float:
    stamp = time.time() if now is None else now
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not math.isfinite(stamp):
        raise ValueError("now must be a finite timestamp")
    return float(stamp)


class AuthenticatedApprovalStore:
    """Persist only token hashes; atomically consume exact-action policy approvals."""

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
                consumed_at REAL,
                policy_hash TEXT
            )""")
            columns = {row[1] for row in db.execute(
                "PRAGMA table_info(authenticated_approvals)"
            )}
            if "policy_hash" not in columns:
                db.execute(
                    "ALTER TABLE authenticated_approvals ADD COLUMN policy_hash TEXT"
                )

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
              arguments: Any, policy_hash: str, ttl_seconds: int = 300,
              now: float | None = None) -> str:
        if not all(isinstance(x, str) and x.strip()
                   for x in (operator_id, server_id, tool_name, policy_hash)):
            raise ValueError("operator_id, server_id, tool_name and policy_hash are required")
        if (isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int)
                or not 1 <= ttl_seconds <= 3600):
            raise ValueError("ttl_seconds must be an integer between 1 and 3600")
        stamp = _timestamp(now)
        args_hash = _canonical_digest(arguments)
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute(
                """INSERT INTO authenticated_approvals
                   (token_hash,operator_id,server_id,tool_name,arguments_hash,
                    expires_at,consumed_at,policy_hash)
                   VALUES(?,?,?,?,?,?,NULL,?)""",
                (token_hash, operator_id, server_id, tool_name,
                 args_hash, stamp + ttl_seconds, policy_hash),
            )
        return token

    def consume(self, token: str, *, operator_id: str, server_id: str,
                tool_name: str, arguments: Any, policy_hash: str,
                now: float | None = None) -> None:
        if (not isinstance(token, str) or not token
                or not all(isinstance(x, str) and x.strip()
                           for x in (operator_id, server_id, tool_name, policy_hash))):
            raise ApprovalDenied("approval denied")
        stamp = _timestamp(now)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        args_hash = _canonical_digest(arguments)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT operator_id, server_id, tool_name, arguments_hash,
                          expires_at, consumed_at, policy_hash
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
                    isinstance(row[6], str) and hmac.compare_digest(row[6], policy_hash),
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
