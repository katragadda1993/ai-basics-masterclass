"""Approval-ticket stores. SQLite stores only ticket hashes, never bearer tokens."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path


class SQLiteApprovalStore:
    """Cross-process, single-use approval ledger backed by local SQLite."""

    def __init__(self, database_path: str) -> None:
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS mcp_approvals (
                    ticket_hash TEXT PRIMARY KEY,
                    request_digest TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_mcp_approvals_expiry "
                "ON mcp_approvals(expires_at)"
            )
        os.chmod(self.path, 0o600)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    @staticmethod
    def _hash(ticket: str) -> str:
        return hashlib.sha256(ticket.encode("utf-8")).hexdigest()

    def issue(self, ticket: str, digest: str, expires_at: float, *, limit: int) -> bool:
        """Persist a ticket, cleaning expired rows and enforcing a hard pending limit."""
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM mcp_approvals WHERE expires_at <= ?", (time.time(),))
            count = connection.execute("SELECT COUNT(*) FROM mcp_approvals").fetchone()[0]
            if count >= limit:
                connection.rollback()
                return False
            connection.execute(
                "INSERT INTO mcp_approvals(ticket_hash,request_digest,expires_at) VALUES(?,?,?)",
                (self._hash(ticket), digest, expires_at),
            )
            connection.commit()
            return True

    def consume(self, ticket: str, digest: str, now: float) -> bool:
        """Atomically delete a ticket before returning whether it matched and was live."""
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT request_digest, expires_at FROM mcp_approvals WHERE ticket_hash=?",
                (self._hash(ticket),),
            ).fetchone()
            connection.execute(
                "DELETE FROM mcp_approvals WHERE ticket_hash=?", (self._hash(ticket),)
            )
            connection.commit()
        return bool(row and row[1] > now and row[0] == digest)
