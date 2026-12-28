"""Durable, secret-free MCP server configuration storage.

Only transport configuration is persisted here. Credentials and arbitrary environment
variables are deliberately excluded until a secret-reference resolver is installed.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .sdk_client import MCPServerConfig


@dataclass(frozen=True, slots=True)
class StoredMCPServer:
    config: MCPServerConfig
    enabled: bool
    risk_overrides: dict[str, str]


class SQLiteMCPConfigStore:
    """SQLite CRUD store for stdio MCP configuration; never stores secret values."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = str(database_path)
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS mcp_server_configs (
                    server_id TEXT PRIMARY KEY,
                    transport TEXT NOT NULL CHECK (transport = 'stdio'),
                    command TEXT NOT NULL,
                    args_json TEXT NOT NULL,
                    cwd TEXT,
                    workspace_root TEXT,
                    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1)),
                    risk_overrides_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _validate(
        config: MCPServerConfig, enabled: bool, risk_overrides: dict[str, str]
    ) -> None:
        if not isinstance(config, MCPServerConfig) or config.transport != "stdio":
            raise ValueError("only typed stdio MCP configurations are currently persistable")
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        if not config.server_id or len(config.server_id) > 128:
            raise ValueError("invalid MCP server ID")
        if not isinstance(config.command, str) or not config.command or len(config.command) > 4096:
            raise ValueError("invalid MCP executable")
        if not isinstance(config.args, tuple) or len(config.args) > 128:
            raise ValueError("args must be a tuple of at most 128 items")
        if any(not isinstance(arg, str) or len(arg) > 4096 or "\x00" in arg for arg in config.args):
            raise ValueError("invalid MCP argument")
        if sum(len(arg.encode("utf-8")) for arg in config.args) > 32768:
            raise ValueError("MCP arguments exceed 32 KiB")
        if any(value not in {"read", "write", "consequential"} for value in risk_overrides.values()):
            raise ValueError("invalid operator risk classification")
        if any(not isinstance(name, str) or not name or len(name) > 128 for name in risk_overrides):
            raise ValueError("invalid tool name in risk overrides")

    def put(
        self, config: MCPServerConfig, *, enabled: bool = True,
        risk_overrides: dict[str, str] | None = None,
    ) -> None:
        overrides = dict(risk_overrides or {})
        self._validate(config, enabled, overrides)
        with closing(self._connect()) as db, db:
            db.execute(
                """
                INSERT INTO mcp_server_configs
                    (server_id, transport, command, args_json, cwd, workspace_root,
                     enabled, risk_overrides_json, updated_at)
                VALUES (?, 'stdio', ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(server_id) DO UPDATE SET
                    command=excluded.command, args_json=excluded.args_json,
                    cwd=excluded.cwd, workspace_root=excluded.workspace_root,
                    enabled=excluded.enabled, risk_overrides_json=excluded.risk_overrides_json,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (config.server_id, config.command, json.dumps(config.args), config.cwd,
                 config.workspace_root, int(enabled), json.dumps(overrides, sort_keys=True)),
            )

    def get(self, server_id: str) -> StoredMCPServer | None:
        with closing(self._connect()) as db, db:
            row = db.execute(
                "SELECT * FROM mcp_server_configs WHERE server_id = ?", (server_id,)
            ).fetchone()
        return self._decode(row) if row is not None else None

    def list(self) -> list[StoredMCPServer]:
        with closing(self._connect()) as db, db:
            rows = db.execute(
                "SELECT * FROM mcp_server_configs ORDER BY server_id"
            ).fetchall()
        return [self._decode(row) for row in rows]

    def delete(self, server_id: str) -> bool:
        with closing(self._connect()) as db, db:
            cursor = db.execute(
                "DELETE FROM mcp_server_configs WHERE server_id = ?", (server_id,)
            )
            return cursor.rowcount == 1

    @staticmethod
    def _decode(row: sqlite3.Row) -> StoredMCPServer:
        args = json.loads(row["args_json"])
        overrides = json.loads(row["risk_overrides_json"])
        if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
            raise ValueError("stored MCP arguments are malformed")
        if not isinstance(overrides, dict) or any(
            value not in {"read", "write", "consequential"} for value in overrides.values()
        ):
            raise ValueError("stored MCP risk overrides are malformed")
        config = MCPServerConfig(
            server_id=row["server_id"], transport=row["transport"],
            command=row["command"], args=tuple(args), cwd=row["cwd"],
            workspace_root=row["workspace_root"],
        )
        return StoredMCPServer(config, bool(row["enabled"]), overrides)
