"""Deterministic, task-scoped MCP tool catalog cache.

Server-provided metadata is untrusted. The cache fingerprints the complete catalog and
never treats descriptions as instructions or permissions.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CatalogSnapshot:
    server_id: str
    fingerprint: str
    tools: tuple[dict[str, Any], ...]


class CatalogCache:
    """One in-memory snapshot per server; changed metadata replaces it atomically."""

    def __init__(self) -> None:
        self._snapshots: dict[str, CatalogSnapshot] = {}

    @staticmethod
    def _canonical(value: Any) -> bytes:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")

    def update(self, server_id: str, tools: list[dict[str, Any]]) -> CatalogSnapshot:
        if not server_id or len(server_id) > 200:
            raise ValueError("Invalid MCP server identity")
        names: set[str] = set()
        normalized: list[dict[str, Any]] = []
        for tool in tools:
            if not isinstance(tool, dict):
                raise ValueError("Each MCP tool definition must be an object")
            name = tool.get("name")
            schema = tool.get("inputSchema")
            if not isinstance(name, str) or not name or len(name) > 200 or name in names:
                raise ValueError("MCP tool names must be unique, non-empty strings")
            if not isinstance(schema, dict):
                raise ValueError(f"Tool {name!r} has no valid inputSchema")
            self._canonical(tool)  # reject non-JSON values and NaN before caching
            names.add(name)
            normalized.append(dict(tool))
        normalized.sort(key=lambda item: item["name"])
        frozen = tuple(normalized)
        fingerprint = hashlib.sha256(self._canonical(frozen)).hexdigest()
        snapshot = CatalogSnapshot(server_id, fingerprint, frozen)
        self._snapshots[server_id] = snapshot
        return snapshot

    def get(self, server_id: str) -> CatalogSnapshot | None:
        return self._snapshots.get(server_id)

    def invalidate(self, server_id: str) -> None:
        self._snapshots.pop(server_id, None)

    def select(self, server_id: str, requested_names: set[str]) -> tuple[dict[str, Any], ...]:
        """Return only explicitly selected schemas; never inject the full server catalog."""
        snapshot = self._snapshots.get(server_id)
        if snapshot is None:
            raise KeyError(f"No catalog is cached for server {server_id!r}")
        by_name = {tool["name"]: tool for tool in snapshot.tools}
        unknown = requested_names - by_name.keys()
        if unknown:
            raise ValueError(f"Unknown MCP tools requested: {', '.join(sorted(unknown))}")
        return tuple(by_name[name] for name in sorted(requested_names))
