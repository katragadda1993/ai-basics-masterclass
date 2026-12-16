"""Approval-ticket stores. SQLite stores only ticket hashes, never bearer tokens."""
from __future__ import annotations

import hashlib
import math
import os
import sqlite3
import stat
import time
from contextlib import closing
from pathlib import Path


class SQLiteApprovalStore:
    """Cross-process, single-use approval ledger backed by local SQLite."""

    _MAX_EPOCH_SECONDS = 253402300799

    @classmethod
    def _validate_epoch(cls, value: object, label: str) -> None:
        """Reject bools, non-finite floats, and epochs outside supported UTC years."""
        if type(value) not in (int, float):
            raise ValueError(f"{label} must be a finite timestamp")
        if type(value) is float and not math.isfinite(value):
            raise ValueError(f"{label} must be a finite timestamp")
        if value < 0 or value > cls._MAX_EPOCH_SECONDS:
            raise ValueError(f"{label} must be Unix seconds in years 1970–9999")

    """Cross-process, single-use approval ledger backed by local SQLite."""

    def __init__(self, database_path: str) -> None:
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # The ledger contains durable authorization state. A private database
        # file is insufficient if another local user can replace it through a
        # writable parent directory. Refuse symlinked parents and enforce a
        # private directory before SQLite creates journals or opens the file.
        parent_stat = self.path.parent.lstat()
        if not stat.S_ISDIR(parent_stat.st_mode) or stat.S_ISLNK(parent_stat.st_mode):
            raise ValueError("Approval database parent must be a real directory")
        os.chmod(self.path.parent, 0o700)
        self._prepare_database_file()
        with closing(self._connect()) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS mcp_approvals (
                    ticket_hash TEXT PRIMARY KEY,
                    request_digest TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending','approved','rejected'))
                )"""
            )
            columns = {row[1] for row in connection.execute("PRAGMA table_info(mcp_approvals)")}
            if "status" not in columns:
                connection.execute(
                    "ALTER TABLE mcp_approvals ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'"
                )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_mcp_approvals_expiry "
                "ON mcp_approvals(expires_at)"
            )
        os.chmod(self.path, 0o600)

    def _prepare_database_file(self) -> None:
        """Create/open only a regular, non-symlink database file.

        O_NOFOLLOW prevents a pre-existing final-component symlink from redirecting
        SQLite to an unrelated file. The descriptor is closed before SQLite opens it;
        callers must still keep the containing directory private to the application
        user to prevent same-user path replacement races.
        """
        flags = os.O_RDWR | os.O_NOFOLLOW
        try:
            descriptor = os.open(self.path, flags)
        except FileNotFoundError:
            descriptor = os.open(
                self.path, flags | os.O_CREAT | os.O_EXCL, 0o600
            )
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise ValueError("Approval database path must be a regular file")
            os.fchmod(descriptor, 0o600)
        finally:
            os.close(descriptor)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    @staticmethod
    def _hash(ticket: str) -> str:
        return hashlib.sha256(ticket.encode("utf-8")).hexdigest()

    def issue(self, ticket: str, digest: str, expires_at: float, *, limit: int) -> bool:
        """Persist a ticket, cleaning expired rows and enforcing a hard pending limit."""
        if not isinstance(ticket, str) or not ticket:
            raise ValueError("Approval ticket must be a non-empty string")
        if not isinstance(digest, str) or not digest:
            raise ValueError("Approval digest must be a non-empty string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Approval pending limit must be a positive integer")
        self._validate_epoch(expires_at, "Approval expiry")
        if expires_at <= time.time():
            raise ValueError("Approval expiry must be in the future")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            # Re-check under the write transaction. A ticket can expire after
            # the fast preflight check but before SQLite acquires its write lock.
            now = time.time()
            connection.execute("DELETE FROM mcp_approvals WHERE expires_at <= ?", (now,))
            if expires_at <= now:
                connection.rollback()
                return False
            count = connection.execute(
                "SELECT COUNT(*) FROM mcp_approvals WHERE status='pending'"
            ).fetchone()[0]
            if count >= limit:
                connection.rollback()
                return False
            connection.execute(
                "INSERT INTO mcp_approvals(ticket_hash,request_digest,expires_at) VALUES(?,?,?)",
                (self._hash(ticket), digest, expires_at),
            )
            connection.commit()
            return True

    def approve(self, ticket: str, now: float) -> bool:
        """Transition one live pending request to approved exactly once."""
        if not isinstance(ticket, str) or not ticket:
            raise ValueError("Approval ticket must be a non-empty string")
        self._validate_epoch(now, "Current time")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE mcp_approvals SET status='approved' "
                "WHERE ticket_hash=? AND status='pending' AND expires_at > ?",
                (self._hash(ticket), now),
            )
            connection.commit()
        return cursor.rowcount == 1

    def reject(self, ticket: str, now: float) -> bool:
        """Reject one live pending request exactly once."""
        if not isinstance(ticket, str) or not ticket:
            raise ValueError("Approval ticket must be a non-empty string")
        if type(now) not in (int, float) or not math.isfinite(now):
            raise ValueError("Current time must be a finite timestamp")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE mcp_approvals SET status='rejected' "
                "WHERE ticket_hash=? AND status='pending' AND expires_at > ?",
                (self._hash(ticket), now),
            )
            connection.commit()
        return cursor.rowcount == 1

    def consume(self, ticket: str, digest: str, now: float) -> bool:
        """Atomically consume one live ticket and opportunistically prune expired tickets."""
        if not isinstance(ticket, str) or not ticket:
            raise ValueError("Approval ticket must be a non-empty string")
        if not isinstance(digest, str) or not digest:
            raise ValueError("Approval digest must be a non-empty string")
        if type(now) not in (int, float) or not math.isfinite(now):
            raise ValueError("Current time must be a finite timestamp")
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT request_digest, expires_at, status FROM mcp_approvals WHERE ticket_hash=?",
                (self._hash(ticket),),
            ).fetchone()
            connection.execute(
                "DELETE FROM mcp_approvals WHERE ticket_hash=?", (self._hash(ticket),)
            )
            # Expired tickets must not accumulate indefinitely when the application
            # only consumes approvals and does not issue new ones.
            connection.execute(
                "DELETE FROM mcp_approvals WHERE expires_at <= ?", (now,)
            )
            connection.commit()
        return bool(row and row[1] > now and row[0] == digest and row[2] == "approved")
