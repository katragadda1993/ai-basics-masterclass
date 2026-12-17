from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from jsonschema import Draft202012Validator


class CatalogCache:
    """Deterministic catalog cache with operator-owned risk labels.

    Discovery data is untrusted: reject malformed schemas and ambiguous names
    before a catalog can be used for invocation or task-scoped tool selection.
    All public reads are defensive deep copies.
    """

    def __init__(self) -> None:
        self._items: dict[str, tuple[str, list[dict[str, Any]]]] = {}

    @staticmethod
    def _normalize(tools: Any, risk_overrides: dict[str, str] | None = None) -> list[dict[str, Any]]:
        if not isinstance(tools, (list, tuple)):
            raise ValueError("tool catalog must be a list")
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        overrides = risk_overrides or {}
        for item in tools:
            row = item.model_dump(mode="json", by_alias=True, exclude_none=True) if hasattr(item, "model_dump") else copy.deepcopy(dict(item))
            if "inputSchema" not in row and "input_schema" in row:
                row["inputSchema"] = row.pop("input_schema")
            name = row.get("name")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("tool name must be a non-empty string")
            if name in seen:
                raise ValueError(f"duplicate tool name {name!r}")
            seen.add(name)
            schema = row.get("inputSchema")
            if not isinstance(schema, dict):
                raise ValueError(f"tool {name!r} has no object input schema")
            try:
                Draft202012Validator.check_schema(schema)
            except Exception as exc:
                raise ValueError(f"tool {name!r} has an invalid input schema") from exc
            if schema.get("type") not in (None, "object"):
                raise ValueError(f"tool {name!r} input schema must describe an object")
            row["_risk"] = overrides.get(name, "write")
            if row["_risk"] not in {"read", "write", "consequential"}:
                raise ValueError(f"invalid operator risk classification for {name!r}")
            rows.append(row)
        unknown = set(overrides) - seen
        if unknown:
            raise ValueError(f"risk overrides reference unknown tools: {', '.join(sorted(unknown))}")
        return sorted(rows, key=lambda x: x["name"])

    def update(self, server_id: str, tools: Any, *, risk_overrides: dict[str, str] | None = None) -> bool:
        if not isinstance(server_id, str) or not server_id.strip():
            raise ValueError("server_id must be a non-empty string")
        rows = self._normalize(tools, risk_overrides)
        encoded = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        changed = server_id not in self._items or self._items[server_id][0] != digest
        self._items[server_id] = (digest, rows)
        return changed

    def fingerprint(self, server_id: str) -> str:
        """Return the current digest of schemas and operator-owned risk labels."""
        try:
            return self._items[server_id][0]
        except KeyError as exc:
            raise ValueError(f"unknown MCP server catalog {server_id!r}") from exc

    def get(self, server_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._items.get(server_id, ("", []))[1])

    def find(self, server_id: str, tool_name: str) -> dict[str, Any] | None:
        return next((x for x in self.get(server_id) if x.get("name") == tool_name), None)

    def validate_arguments(self, server_id: str, tool_name: str, arguments: Any) -> dict[str, Any]:
        """Validate untrusted model-supplied arguments; this is not authorization."""
        tool = self.find(server_id, tool_name)
        if tool is None:
            raise ValueError(f"unknown MCP tool {tool_name!r} on server {server_id!r}")
        if not isinstance(arguments, dict):
            raise ValueError("MCP tool arguments must be a JSON object")
        validator = Draft202012Validator(tool["inputSchema"])
        errors = sorted(validator.iter_errors(arguments), key=lambda error: list(error.path))
        if errors:
            first = errors[0]
            location = ".".join(str(part) for part in first.absolute_path) or "<root>"
            raise ValueError(
                f"invalid arguments for MCP tool {tool_name!r} at {location}: {first.message}"
            )
        return copy.deepcopy(arguments)
