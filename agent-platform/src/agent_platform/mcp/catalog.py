"""Deterministic, task-scoped MCP tool catalog cache.

Server-provided metadata is untrusted. Catalog validation never grants permissions.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError


@dataclass(frozen=True, slots=True)
class CatalogSnapshot:
    server_id: str
    fingerprint: str
    tools: tuple[dict[str, Any], ...]


class CatalogCache:
    """One in-memory snapshot per server; changed metadata replaces it atomically."""

    def __init__(self, *, max_tools: int = 512, max_catalog_bytes: int = 4_000_000,
                 max_tool_bytes: int = 256_000, max_description_chars: int = 16_000,
                 max_schema_depth: int = 32, max_schema_nodes: int = 10_000) -> None:
        if min(max_tools, max_catalog_bytes, max_tool_bytes, max_description_chars,
               max_schema_depth, max_schema_nodes) < 1:
            raise ValueError("Catalog limits must be positive")
        self.max_tools = max_tools
        self.max_catalog_bytes = max_catalog_bytes
        self.max_tool_bytes = max_tool_bytes
        self.max_description_chars = max_description_chars
        self.max_schema_depth = max_schema_depth
        self.max_schema_nodes = max_schema_nodes
        self._snapshots: dict[str, CatalogSnapshot] = {}

    @staticmethod
    def _canonical(value: Any) -> bytes:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")

    @staticmethod
    def _validate_schema(name: str, schema: dict[str, Any]) -> None:
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as exc:
            raise ValueError(f"Tool {name!r} has an invalid JSON Schema: {exc.message}") from exc

    def _check_schema_complexity(self, name: str, schema: dict[str, Any]) -> None:
        """Bound traversal work before invoking the JSON Schema validator."""
        # Track only the active DFS ancestry: shared immutable subtrees are valid,
        # while an object reachable from its own descendants is a true cycle.
        stack: list[tuple[Any, int, bool]] = [(schema, 1, False)]
        active: set[int] = set()
        nodes = 0
        while stack:
            value, depth, exiting = stack.pop()
            if exiting:
                active.remove(id(value))
                continue
            nodes += 1
            if nodes > self.max_schema_nodes:
                raise ValueError(f"Tool {name!r} schema exceeds the node limit")
            if depth > self.max_schema_depth:
                raise ValueError(f"Tool {name!r} schema exceeds the depth limit")
            if isinstance(value, (dict, list)):
                identity = id(value)
                if identity in active:
                    raise ValueError(f"Tool {name!r} schema contains a cyclic structure")
                active.add(identity)
                stack.append((value, depth, True))
                children = list(value.values()) if isinstance(value, dict) else value
                stack.extend((child, depth + 1, False) for child in reversed(children))

    def update(self, server_id: str, tools: list[dict[str, Any]]) -> CatalogSnapshot:
        if not server_id or len(server_id) > 200:
            raise ValueError("Invalid MCP server identity")
        if len(tools) > self.max_tools:
            raise ValueError(f"MCP catalog exceeds the {self.max_tools}-tool limit")
        names: set[str] = set()
        normalized: list[dict[str, Any]] = []
        total_bytes = 0
        for tool in tools:
            if not isinstance(tool, dict):
                raise ValueError("Each MCP tool definition must be an object")
            name = tool.get("name")
            schema = tool.get("inputSchema")
            if not isinstance(name, str) or not name or len(name) > 200 or name in names:
                raise ValueError("MCP tool names must be unique, non-empty strings")
            if not isinstance(schema, dict):
                raise ValueError(f"Tool {name!r} has no valid inputSchema")
            description = tool.get("description", "")
            if not isinstance(description, str) or len(description) > self.max_description_chars:
                raise ValueError(f"Tool {name!r} has an invalid or oversized description")
            self._check_schema_complexity(name, schema)
            encoded = self._canonical(tool)
            if len(encoded) > self.max_tool_bytes:
                raise ValueError(f"Tool {name!r} exceeds the per-tool metadata limit")
            total_bytes += len(encoded)
            if total_bytes > self.max_catalog_bytes:
                raise ValueError("MCP catalog exceeds the configured metadata limit")
            self._validate_schema(name, schema)
            names.add(name)
            normalized.append(copy.deepcopy(tool))
        normalized.sort(key=lambda item: item["name"])
        frozen = tuple(normalized)
        fingerprint = hashlib.sha256(self._canonical(frozen)).hexdigest()
        snapshot = CatalogSnapshot(server_id, fingerprint, frozen)
        self._snapshots[server_id] = snapshot
        return self._copy_snapshot(snapshot)

    @staticmethod
    def _copy_snapshot(snapshot: CatalogSnapshot) -> CatalogSnapshot:
        return CatalogSnapshot(
            snapshot.server_id, snapshot.fingerprint, tuple(copy.deepcopy(snapshot.tools))
        )

    def get(self, server_id: str) -> CatalogSnapshot | None:
        snapshot = self._snapshots.get(server_id)
        return self._copy_snapshot(snapshot) if snapshot is not None else None

    def invalidate(self, server_id: str) -> None:
        self._snapshots.pop(server_id, None)

    def select(self, server_id: str, requested_names: set[str]) -> tuple[dict[str, Any], ...]:
        """Return copied schemas for explicitly selected tools only."""
        snapshot = self._snapshots.get(server_id)
        if snapshot is None:
            raise KeyError(f"No catalog is cached for server {server_id!r}")
        by_name = {tool["name"]: tool for tool in snapshot.tools}
        unknown = requested_names - by_name.keys()
        if unknown:
            raise ValueError(f"Unknown MCP tools requested: {', '.join(sorted(unknown))}")
        return tuple(copy.deepcopy(by_name[name]) for name in sorted(requested_names))

    def validate_arguments(
        self, server_id: str, tool_name: str, arguments: dict[str, Any]
    ) -> None:
        """Validate untrusted caller arguments against the cached tool schema."""
        selected = self.select(server_id, {tool_name})[0]
        if not isinstance(arguments, dict):
            raise ValueError("MCP tool arguments must be an object")
        try:
            Draft202012Validator(selected["inputSchema"]).validate(arguments)
        except ValidationError as exc:
            path = ".".join(str(part) for part in exc.absolute_path)
            location = f" at {path}" if path else ""
            raise ValueError(f"Invalid arguments for {tool_name!r}{location}: {exc.message}") from exc
