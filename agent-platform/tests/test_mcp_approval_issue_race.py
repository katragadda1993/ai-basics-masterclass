from __future__ import annotations

import sqlite3
from typing import Any

from agent_platform.mcp import approval_store
from agent_platform.mcp.approval_store import SQLiteApprovalStore


def test_ticket_expiring_before_write_lock_is_not_inserted(
    tmp_path: Any, monkeypatch: Any
) -> None:
    store = SQLiteApprovalStore(str(tmp_path / "approvals.sqlite3"))
    # The preflight check sees a live ticket; SQLite lock acquisition then
    # crosses its expiry boundary. The transaction must reject, not persist it.
    moments = iter((9.0, 10.0))
    monkeypatch.setattr(approval_store.time, "time", lambda: next(moments))

    assert not store.issue("late-ticket", "digest", 10.0, limit=1)

    with sqlite3.connect(store.path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
    assert count == 0
