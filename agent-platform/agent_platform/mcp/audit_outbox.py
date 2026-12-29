from __future__ import annotations

import json
import math
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any, Literal

TerminalState = Literal["completed", "failed", "outcome_unknown"]


class SQLiteAuditOutbox:
    """Durable at-least-once relay for audit events, never for external actions.

    The event ID is the downstream deduplication key. Expired relay leases are
    returned to pending with the same ID; consumers must be idempotent.
    """

    def __init__(self, path: str) -> None:
        if path == ":memory:":
            raise ValueError("audit outbox requires a file-backed SQLite database")
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                """CREATE TABLE IF NOT EXISTS audit_outbox (
                    event_id TEXT PRIMARY KEY,
                    operation_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN
                        ('pending','dispatched','completed','failed','outcome_unknown')),
                    attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
                    lease_until REAL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )"""
            )
            columns = {row["name"] for row in db.execute("PRAGMA table_info(audit_outbox)")}
            if "lease_token" not in columns:
                db.execute("ALTER TABLE audit_outbox ADD COLUMN lease_token TEXT")
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_outbox_pending "
                "ON audit_outbox(state, created_at, event_id)"
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _now(value: float | None) -> float:
        result = time.time() if value is None else value
        if isinstance(result, bool) or not isinstance(result, (int, float)) or not math.isfinite(result):
            raise ValueError("timestamp must be finite")
        return float(result)

    @staticmethod
    def _payload(value: dict[str, Any]) -> str:
        if not isinstance(value, dict):
            raise ValueError("audit payload must be a JSON object")
        try:
            encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("audit payload must contain finite JSON values") from exc
        if len(encoded.encode("utf-8")) > 131_072:
            raise ValueError("audit payload exceeds 128 KiB")
        return encoded

    def enqueue(
        self, event_id: str, operation_id: str, payload: dict[str, Any], *, now: float | None = None
    ) -> bool:
        """Persist once. Return False for an identical replay; reject key reuse."""
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError("event_id must be non-empty")
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id must be non-empty")
        encoded = self._payload(payload)
        stamp = self._now(now)
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT operation_id, payload FROM audit_outbox WHERE event_id=?",
                (event_id,),
            ).fetchone()
            if row is not None:
                db.rollback()
                if row["operation_id"] != operation_id or row["payload"] != encoded:
                    raise ValueError("event_id already exists with different content")
                return False
            db.execute(
                "INSERT INTO audit_outbox(event_id,operation_id,payload,state,created_at,updated_at) "
                "VALUES(?,?,?,'pending',?,?)",
                (event_id, operation_id, encoded, stamp, stamp),
            )
            db.commit()
        return True

    def claim(
        self, *, limit: int = 50, lease_seconds: float = 30,
        max_attempts: int = 5, now: float | None = None,
    ) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer in [1, 500]")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, (int, float)) or not math.isfinite(lease_seconds) or not 1 <= lease_seconds <= 3600:
            raise ValueError("lease_seconds must be finite and in [1, 3600]")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
            raise ValueError("max_attempts must be an integer in [1, 100]")
        stamp = self._now(now)
        claimed: list[dict[str, Any]] = []
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            # A relay crash may cause duplicate delivery. Requeue only the audit
            # event with its stable event_id; never retry the represented action.
            db.execute(
                "UPDATE audit_outbox SET state='pending', lease_until=NULL, updated_at=? "
                "WHERE state='dispatched' AND lease_until<=?",
                (stamp, stamp),
            )
            # A poison event must not be retried forever or starve later events.
            # Exhaustion applies only to audit delivery, never to the represented action.
            db.execute(
                "UPDATE audit_outbox SET state='failed', lease_until=NULL, updated_at=? "
                "WHERE state='pending' AND attempts>=?",
                (stamp, max_attempts),
            )
            rows = db.execute(
                "SELECT event_id,operation_id,payload,attempts FROM audit_outbox "
                "WHERE state='pending' AND attempts<? "
                "ORDER BY created_at,event_id LIMIT ?",
                (max_attempts, limit),
            ).fetchall()
            for row in rows:
                lease_token = uuid.uuid4().hex
                db.execute(
                    "UPDATE audit_outbox SET state='dispatched', attempts=attempts+1, "
                    "lease_until=?, lease_token=?, updated_at=? "
                    "WHERE event_id=? AND state='pending'",
                    (stamp + float(lease_seconds), lease_token, stamp, row["event_id"]),
                )
                claimed.append({
                    "event_id": row["event_id"],
                    "operation_id": row["operation_id"],
                    "payload": json.loads(row["payload"]),
                    "attempt": int(row["attempts"]) + 1,
                    "lease_token": lease_token,
                })
            db.commit()
        return claimed

    def finish(
        self,
        event_id: str,
        state: TerminalState,
        *,
        lease_token: str,
        now: float | None = None,
    ) -> bool:
        if state not in ("completed", "failed", "outcome_unknown"):
            raise ValueError("invalid terminal state")
        if not isinstance(lease_token, str) or not lease_token:
            raise ValueError("lease_token must be non-empty")
        stamp = self._now(now)
        with closing(self._connect()) as db:
            cursor = db.execute(
                "UPDATE audit_outbox SET state=?, lease_until=NULL, lease_token=NULL, updated_at=? "
                "WHERE event_id=? AND state='dispatched' AND lease_token=? AND lease_until>?",
                (state, stamp, event_id, lease_token, stamp),
            )
            return cursor.rowcount == 1

    def get(self, event_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT event_id,operation_id,payload,state,attempts,lease_until,created_at,updated_at "
                "FROM audit_outbox WHERE event_id=?",
                (event_id,),
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["payload"] = json.loads(result["payload"])
        return result
