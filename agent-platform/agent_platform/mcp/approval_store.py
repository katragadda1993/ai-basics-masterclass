from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import time
import math
from pathlib import Path
from typing import Any


class SQLiteApprovalStore:
    """Durable, argument-bound, policy-bound, expiring single-use tickets."""

    def __init__(self, path: str, *, ttl_seconds: int = 900) -> None:
        # Bound approval lifetime and reject bool/fractional values.
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 1 <= ttl_seconds <= 86_400:
            raise ValueError("ttl_seconds must be an integer in [1, 86400]")
        self.path = str(path)
        self.ttl_seconds = ttl_seconds
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                "CREATE TABLE IF NOT EXISTS approvals ("
                "id TEXT PRIMARY KEY, operator_id TEXT, server_id TEXT NOT NULL, "
                "tool_name TEXT NOT NULL, args_hash TEXT NOT NULL, expires REAL NOT NULL, "
                "state TEXT NOT NULL CHECK(state IN ('pending','approved','rejected','consumed')), "
                "policy_hash TEXT)"
            )
            columns = {row["name"] for row in db.execute("PRAGMA table_info(approvals)")}
            if "operator_id" not in columns:
                db.execute("ALTER TABLE approvals ADD COLUMN operator_id TEXT")
            if "policy_hash" not in columns:
                db.execute("ALTER TABLE approvals ADD COLUMN policy_hash TEXT")
            # Match the operator/state/expiry filters and keyset ordering. This is
            # created after additive migrations so older databases are covered.
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_approvals_inbox "
                "ON approvals(operator_id, state, expires, id)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS approval_events ("
                "event_id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT NOT NULL, "
                "operator_id TEXT NOT NULL, server_id TEXT NOT NULL, tool_name TEXT NOT NULL, "
                "decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')), "
                "occurred_at REAL NOT NULL)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_approval_events_operator "
                "ON approval_events(operator_id, event_id DESC)"
            )

    @staticmethod
    def _timestamp(now: float | None) -> float:
        stamp = time.time() if now is None else now
        if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not math.isfinite(stamp):
            raise ValueError("now must be a finite timestamp")
        return float(stamp)

    def list_pending(
        self, operator_id: str, *, now: float | None = None, limit: int = 100,
        after_expires: float | None = None, after_ticket: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return a bounded keyset page; use the final row as the next cursor.

        The expiry/ticket pair is a stable unique ordering. It avoids offset
        shifts when new approvals arrive before the current page. Arguments
        and argument hashes are never projected into the inbox.
        """
        if not isinstance(operator_id, str) or not operator_id.strip():
            raise ValueError("operator_id must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer in [1, 500]")
        if (after_expires is None) != (after_ticket is None):
            raise ValueError("after_expires and after_ticket must be provided together")
        stamp = self._timestamp(now)
        params: list[Any] = [operator_id, stamp]
        cursor_sql = ""
        if after_expires is not None:
            cursor_time = self._timestamp(after_expires)
            if not isinstance(after_ticket, str) or not after_ticket:
                raise ValueError("after_ticket must be a non-empty string")
            cursor_sql = " AND (expires > ? OR (expires = ? AND id > ?))"
            params.extend([cursor_time, cursor_time, after_ticket])
        params.append(limit)
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, operator_id, server_id, tool_name, expires, state "
                "FROM approvals WHERE operator_id=? AND state='pending' AND expires>?"
                + cursor_sql + " ORDER BY expires ASC, id ASC LIMIT ?",
                params,
            ).fetchall()
        return [
            {
                "ticket": row["id"],
                "operator_id": row["operator_id"],
                "server_id": row["server_id"],
                "tool_name": row["tool_name"],
                "expires": float(row["expires"]),
                "state": row["state"],
            }
            for row in rows
        ]

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def _hash(value: dict[str, Any]) -> str:
        """Hash bounded JSON arguments without accepting ambiguous Python values.

        The approval store is also a public security boundary: callers outside
        the catalog validator must not be able to make it serialize arbitrary
        objects, non-string keys, deeply nested structures or unbounded payloads.
        """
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
            raw = json.dumps(
                value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False,
            )
            encoded = raw.encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("approval arguments are not valid finite JSON") from exc
        if len(encoded) > 262_144:
            raise ValueError("approval arguments exceeded the 256 KiB limit")
        return hashlib.sha256(encoded).hexdigest()

    def issue(
        self, operator_id: str, server_id: str, tool_name: str,
        arguments: dict[str, Any], *, policy_hash: str | None = None,
        now: float | None = None,
    ) -> str:
        if not isinstance(operator_id, str) or not operator_id.strip():
            raise ValueError("operator_id must be a non-empty string")
        if not isinstance(server_id, str) or not server_id.strip():
            raise ValueError("server_id must be a non-empty string")
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("tool_name must be a non-empty string")
        if not isinstance(policy_hash, str) or not policy_hash.strip():
            raise ValueError("policy_hash is required for approval-bound execution")
        stamp = self._timestamp(now)
        ticket = secrets.token_urlsafe(24)
        with self._connect() as db:
            db.execute(
                "INSERT INTO approvals "
                "(id,operator_id,server_id,tool_name,args_hash,expires,state,policy_hash) "
                "VALUES(?,?,?,?,?,?, 'pending', ?)",
                (ticket, operator_id, server_id, tool_name, self._hash(arguments),
                 stamp + self.ttl_seconds, policy_hash),
            )
        return ticket

    def approve(self, ticket: str, operator_id: str, *, now: float | None = None) -> bool:
        stamp = self._timestamp(now)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state, expires, operator_id, server_id, tool_name "
                "FROM approvals WHERE id=?", (ticket,)
            ).fetchone()
            ok = bool(
                row and row["state"] == "pending" and row["expires"] > stamp
                and row["operator_id"] == operator_id
            )
            if ok:
                db.execute(
                    "UPDATE approvals SET state='approved' WHERE id=? AND state='pending'",
                    (ticket,),
                )
                db.execute(
                    "INSERT INTO approval_events "
                    "(ticket_id,operator_id,server_id,tool_name,decision,occurred_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (ticket, operator_id, row["server_id"], row["tool_name"], "approved", stamp),
                )
            db.execute("COMMIT")
        return ok

    def reject(self, ticket: str, operator_id: str, *, now: float | None = None) -> bool:
        stamp = self._timestamp(now)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT state, expires, operator_id, server_id, tool_name "
                "FROM approvals WHERE id=?", (ticket,)
            ).fetchone()
            ok = bool(
                row and row["state"] == "pending" and row["expires"] > stamp
                and row["operator_id"] == operator_id
            )
            if ok:
                db.execute("UPDATE approvals SET state='rejected' WHERE id=?", (ticket,))
                db.execute(
                    "INSERT INTO approval_events "
                    "(ticket_id,operator_id,server_id,tool_name,decision,occurred_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (ticket, operator_id, row["server_id"], row["tool_name"], "rejected", stamp),
                )
            db.execute("COMMIT")
        return ok

    def consume(
        self, ticket: str, operator_id: str, server_id: str, tool_name: str,
        arguments: dict[str, Any], *, policy_hash: str | None = None,
        now: float | None = None,
    ) -> bool:
        # A missing policy fingerprint must never downgrade an approval to an
        # unbound capability. Fail closed before touching the database.
        if not isinstance(policy_hash, str) or not policy_hash.strip():
            return False
        if not all(isinstance(value, str) and value.strip() for value in
                   (operator_id, server_id, tool_name)):
            return False
        stamp = self._timestamp(now)
        digest = self._hash(arguments)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM approvals WHERE id=?", (ticket,)).fetchone()
            ok = bool(
                row and row["state"] == "approved" and row["expires"] > stamp
                and row["operator_id"] == operator_id and row["server_id"] == server_id
                and row["tool_name"] == tool_name
                and secrets.compare_digest(row["args_hash"], digest)
                and row["policy_hash"] == policy_hash
            )
            if ok:
                db.execute(
                    "UPDATE approvals SET state='consumed' WHERE id=? AND state='approved'",
                    (ticket,),
                )
            db.execute("COMMIT")
        return ok

    def list_events(
        self, operator_id: str, *, limit: int = 100, before_event_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """List decision events for one operator; never expose tool arguments."""
        if not isinstance(operator_id, str) or not operator_id.strip():
            raise ValueError("operator_id must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer in [1, 500]")
        if before_event_id is not None and (
            isinstance(before_event_id, bool) or not isinstance(before_event_id, int)
            or before_event_id < 1
        ):
            raise ValueError("before_event_id must be a positive integer")
        with self._connect() as db:
            if before_event_id is None:
                rows = db.execute(
                    "SELECT event_id,ticket_id,operator_id,server_id,tool_name,decision,occurred_at "
                    "FROM approval_events WHERE operator_id=? ORDER BY event_id DESC LIMIT ?",
                    (operator_id, limit),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT event_id,ticket_id,operator_id,server_id,tool_name,decision,occurred_at "
                    "FROM approval_events WHERE operator_id=? AND event_id<? "
                    "ORDER BY event_id DESC LIMIT ?",
                    (operator_id, before_event_id, limit),
                ).fetchall()
        return [
            {
                "event_id": row["event_id"], "ticket": row["ticket_id"],
                "operator_id": row["operator_id"], "server_id": row["server_id"],
                "tool_name": row["tool_name"], "decision": row["decision"],
                "occurred_at": float(row["occurred_at"]),
            }
            for row in rows
        ]
