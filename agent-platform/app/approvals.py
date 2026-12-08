"""Persistent, action-bound approval requests.

Approvals are records only: this module never executes the approved action.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from . import db

SENSITIVE_KEY = re.compile(r"(password|secret|token|api[_-]?key|authorization|cookie)", re.I)
MAX_PAYLOAD_BYTES = 64 * 1024
MAX_APPROVALS_PER_TASK = 100


def _validate_payload(value: Any, depth: int = 0) -> None:
    if depth > 8:
        raise ValueError("Approval payload nesting exceeds 8 levels")
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str) or SENSITIVE_KEY.search(key):
                raise ValueError("Approval payload must not contain credential-like fields")
            _validate_payload(child, depth + 1)
    elif isinstance(value, list):
        if len(value) > 100:
            raise ValueError("Approval payload list is too large")
        for child in value:
            _validate_payload(child, depth + 1)
    elif value is not None and not isinstance(value, (str, int, float, bool)):
        raise ValueError("Approval payload must contain JSON values only")
    elif isinstance(value, str) and len(value) > 4000:
        raise ValueError("Approval payload string is too long")


def _canonical_payload(payload: Any) -> str:
    """Validate and serialize a bounded canonical payload for durable review."""
    _validate_payload(payload)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False)
    if len(canonical.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise ValueError(f"Approval payload exceeds {MAX_PAYLOAD_BYTES} bytes")
    return canonical


def init_approvals() -> None:
    with db.connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS approvals (
            approval_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            action_type TEXT NOT NULL,
            summary TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            payload_sha256 TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected','expired')),
            actor TEXT,
            decision_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            decided_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_approvals_task ON approvals(task_id,created_at);
        """)


def create_approval(task_id: str, action_type: str, summary: str,
                    payload: dict[str, Any], ttl_seconds: int = 600) -> dict[str, Any]:
    if not isinstance(action_type, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{1,63}", action_type):
        raise ValueError("Invalid action type")
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 500:
        raise ValueError("Summary must contain 1–500 characters")
    if not isinstance(payload, dict):
        raise ValueError("Approval payload must be a JSON object")
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 30 <= ttl_seconds <= 3600:
        raise ValueError("Approval expiry must be between 30 and 3600 seconds")
    canonical = _canonical_payload(payload)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    approval_id = str(uuid.uuid4())
    with db.connect() as conn:
        # Serialize the per-task quota check with insertion so concurrent requests
        # cannot each observe spare capacity and exceed the bound.
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone() is None:
            raise KeyError("Task not found")
        count = conn.execute(
            "SELECT COUNT(*) FROM approvals WHERE task_id=?", (task_id,)
        ).fetchone()[0]
        if count >= MAX_APPROVALS_PER_TASK:
            raise ValueError(f"Task approval limit of {MAX_APPROVALS_PER_TASK} reached")
        conn.execute(
            """INSERT INTO approvals
               (approval_id,task_id,action_type,summary,payload_json,payload_sha256,status,created_at,expires_at)
               VALUES(?,?,?,?,?,?,'pending',?,?)""",
            (approval_id, task_id, action_type, summary.strip(), canonical, digest,
             now.isoformat(), (now + timedelta(seconds=ttl_seconds)).isoformat()),
        )
        conn.execute(
            "INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (task_id, "approval_requested", f"Approval requested: {action_type} ({digest[:12]})", now.isoformat()),
        )
    return get_approval(task_id, approval_id)


def _verify_payload_integrity(row: Any) -> dict[str, Any]:
    """Fail closed if persisted approval content no longer matches its approved digest."""
    try:
        payload = json.loads(row["payload_json"])
        canonical = _canonical_payload(payload)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("Stored approval payload failed integrity validation") from exc
    actual = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(actual, row["payload_sha256"]):
        raise ValueError("Stored approval payload digest mismatch; approval is unusable")
    return payload


def get_approval(task_id: str, approval_id: str) -> dict[str, Any] | None:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM approvals WHERE task_id=? AND approval_id=?",
                           (task_id, approval_id)).fetchone()
        if row is None:
            return None
        _verify_payload_integrity(row)
        return dict(row)


def list_approvals(task_id: str) -> list[dict[str, Any]]:
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute(
            "SELECT * FROM approvals WHERE task_id=? ORDER BY created_at", (task_id,)
        ).fetchall()]
    for row in rows:
        _verify_payload_integrity(row)
    now = datetime.now(timezone.utc).isoformat()
    for row in rows:
        if row["status"] == "pending" and row["expires_at"] <= now:
            decide_approval(task_id, row["approval_id"], "expired", "system")
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute(
            "SELECT * FROM approvals WHERE task_id=? ORDER BY created_at", (task_id,)
        ).fetchall()]
    for row in rows:
        _verify_payload_integrity(row)
    return rows


def decide_approval(task_id: str, approval_id: str, decision: str,
                    actor: str = "local_operator", note: str = "") -> dict[str, Any]:
    if decision not in {"approved", "rejected", "expired"}:
        raise ValueError("Decision must be approved or rejected")
    if not isinstance(note, str) or len(note) > 1000:
        raise ValueError("Decision note must be at most 1000 characters")
    now = datetime.now(timezone.utc)
    with db.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM approvals WHERE task_id=? AND approval_id=?",
            (task_id, approval_id),
        ).fetchone()
        if row is None:
            raise KeyError("Approval not found")
        _verify_payload_integrity(row)
        if row["status"] != "pending":
            if row["status"] == decision and row["decision_note"] == note:
                return dict(row)
            raise FileExistsError("Approval is no longer pending")
        if row["expires_at"] <= now.isoformat():
            decision = "expired"
            actor = "system"
            note = "Approval expired before decision"
        conn.execute(
            "UPDATE approvals SET status=?,actor=?,decision_note=?,decided_at=? WHERE approval_id=? AND status='pending'",
            (decision, actor, note, now.isoformat(), approval_id),
        )
        conn.execute(
            "INSERT INTO events(task_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (task_id, "approval_decided", f"Approval {approval_id} {decision}; action was not executed", now.isoformat()),
        )
        updated = conn.execute("SELECT * FROM approvals WHERE approval_id=?", (approval_id,)).fetchone()
        return dict(updated)
