from __future__ import annotations
import hashlib, json
from typing import Any

class CatalogCache:
    """Deterministic in-memory catalog; digest changes invalidate stale entries."""
    def __init__(self) -> None:
        self._items: dict[str, tuple[str, list[dict[str, Any]]]] = {}

    @staticmethod
    def _normalize(tools: Any) -> list[dict[str, Any]]:
        rows = []
        for item in tools:
            row = item.model_dump(mode="json", exclude_none=True) if hasattr(item, "model_dump") else dict(item)
            rows.append(row)
        return sorted(rows, key=lambda x: str(x.get("name", "")))

    def update(self, server_id: str, tools: Any) -> bool:
        rows = self._normalize(tools)
        encoded = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        changed = server_id not in self._items or self._items[server_id][0] != digest
        self._items[server_id] = (digest, rows)
        return changed

    def get(self, server_id: str) -> list[dict[str, Any]]:
        return [dict(x) for x in self._items.get(server_id, ("", []))[1]]

    def find(self, server_id: str, tool_name: str) -> dict[str, Any] | None:
        return next((dict(x) for x in self.get(server_id) if x.get("name") == tool_name), None)
