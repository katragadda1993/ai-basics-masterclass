from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


def _reject_external_schema_references(value: Any, *, path: str = "$") -> None:
    """Reject external refs and cycles while bounding untrusted schema traversal.

    Local fragment references remain supported. Active-path tracking rejects
    cycles without rejecting shared acyclic schema fragments.
    """
    pending: list[tuple[Any, str, int, bool]] = [(value, path, 0, False)]
    active: set[int] = set()
    visited = 0
    while pending:
        current, current_path, depth, exiting = pending.pop()
        if exiting:
            active.remove(id(current))
            continue
        visited += 1
        if depth > 64:
            raise ValueError("MCP schema exceeded the maximum nesting depth")
        if visited > 20_000:
            raise ValueError("MCP schema exceeded the maximum node count")
        if isinstance(current, (dict, list)):
            identity = id(current)
            if identity in active:
                raise ValueError(f"MCP schema contains a cyclic reference at {current_path}")
            active.add(identity)
            pending.append((current, current_path, depth, True))
        if isinstance(current, dict):
            if "$id" in current:
                raise ValueError(f"external schema identifiers are not allowed at {current_path}")
            for keyword in ("$ref", "$dynamicRef"):
                reference = current.get(keyword)
                if reference is not None and (
                    not isinstance(reference, str) or not reference.startswith("#")
                ):
                    raise ValueError(
                        f"external schema reference is not allowed at {current_path}.{keyword}"
                    )
            pending.extend(
                (child, f"{current_path}.{key}", depth + 1, False)
                for key, child in reversed(list(current.items()))
            )
        elif isinstance(current, list):
            pending.extend(
                (child, f"{current_path}[{index}]", depth + 1, False)
                for index, child in reversed(list(enumerate(current)))
            )


_CONSEQUENTIAL_ACTION_TOKENS = frozenset({
    "approve", "archive", "deploy", "delete", "destroy", "disable", "grant",
    "fork", "invite", "merge", "publish", "purchase", "release", "remove",
    "revoke", "review", "send", "transfer", "push", "dispatch",
    "deployment",
})


_WRITE_ACTION_TOKENS = frozenset({
    "add", "assign", "cancel", "close", "comment", "create", "edit", "label",
    "move", "open", "pin", "reopen", "replace", "request", "rename", "resolve",
    "reset", "set", "star", "submit", "unlabel", "unpin", "unresolve", "unstar",
    "unlock", "unwatch", "update", "upload", "watch", "write",
})


def _tool_name_tokens(tool_name: str) -> set[str]:
    """Normalize common MCP naming styles before conservative risk inference.

    Servers use snake_case, kebab-case, dotted namespaces and camelCase. A
    classifier that only splits underscores can miss e.g. ``github.setLabel``.
    Unknown tools retain the default write policy.
    """
    expanded = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", tool_name)
    return {part.casefold() for part in re.split(r"[^A-Za-z0-9]+", expanded) if part}


def _requires_write_approval(tool_name: str) -> bool:
    """Infer a minimum write risk from common mutation verbs."""
    return bool(_tool_name_tokens(tool_name) & _WRITE_ACTION_TOKENS)


def _requires_consequential_approval(
    tool_name: str, annotations: Any = None
) -> bool:
    """Apply a conservative approval floor to names and MCP tool annotations.

    MCP annotations are server-supplied hints, not trusted authorization.
    A destructiveHint can only raise the required risk; readOnlyHint can never
    lower an operator's configured risk or bypass the approval boundary.
    """
    tokens = _tool_name_tokens(tool_name)
    name_requires_approval = bool(tokens & _CONSEQUENTIAL_ACTION_TOKENS) or any(
        phrase <= tokens
        for phrase in ({"create", "pull", "request"}, {"open", "pull", "request"},
                       {"push", "change"}, {"push", "changes"},
                       {"run", "workflow"}, {"trigger", "workflow"},
                       {"start", "workflow"}, {"schedule", "workflow"},
                       {"run", "pipeline"}, {"execute", "pipeline"},
                       {"execute", "job"}, {"execute", "workflow"},
                       {"run", "job"}, {"start", "pipeline"},
                       {"trigger", "pipeline"}, {"schedule", "job"},
                       {"launch", "workflow"}, {"launch", "deployment"},
                       {"start", "deployment"}, {"rerun", "workflow"},
                       {"rerun", "job"})
    )
    destructive_hint = (
        isinstance(annotations, dict) and annotations.get("destructiveHint") is True
    )
    return name_requires_approval or destructive_hint


def _preflight_catalog_value(
    value: Any, *, max_depth: int = 64, max_nodes: int = 20_000,
    max_string_bytes: int = 131_072,
) -> None:
    """Bound catalog data and reject cycles without rejecting shared subtrees."""
    pending: list[tuple[Any, int, bool]] = [(value, 0, False)]
    active: set[int] = set()
    visited = 0
    string_bytes = 0
    while pending:
        current, depth, exiting = pending.pop()
        if exiting:
            active.remove(id(current))
            continue
        visited += 1
        if depth > max_depth:
            raise ValueError("MCP catalog exceeded the maximum nesting depth")
        if visited > max_nodes:
            raise ValueError("MCP catalog exceeded the maximum node count")
        if isinstance(current, (dict, list, tuple)):
            identity = id(current)
            if identity in active:
                raise ValueError("MCP catalog contains a cyclic reference")
            active.add(identity)
            pending.append((current, depth, True))
        if isinstance(current, dict):
            for key, child in reversed(list(current.items())):
                if not isinstance(key, str):
                    raise ValueError("MCP catalog object keys must be strings")
                string_bytes += len(key.encode("utf-8"))
                pending.append((child, depth + 1, False))
        elif isinstance(current, (list, tuple)):
            pending.extend((child, depth + 1, False) for child in reversed(current))
        elif isinstance(current, str):
            string_bytes += len(current.encode("utf-8"))
        elif isinstance(current, float):
            if not math.isfinite(current):
                raise ValueError("MCP catalog contains a non-finite number")
        elif current is not None and not isinstance(current, (bool, int)):
            raise ValueError("MCP catalog contains a non-JSON value")
        if string_bytes > max_string_bytes:
            raise ValueError("MCP catalog exceeded the string-data limit")


class CatalogCache:
    """Bounded deterministic cache for untrusted MCP tool catalogs.

    Schemas are validated before storage. Catalog size/count limits protect
    memory and model context budgets; fingerprints invalidate stale catalogs.
    Operator-owned risk labels are included in the fingerprint.
    """

    def __init__(
        self, *, max_tools: int = 256, max_catalog_bytes: int = 2_097_152,
        max_tool_bytes: int = 131_072, state_path: str | None = None,
        deployment_epoch: str | None = None,
    ) -> None:
        for name, value, maximum in (
            ("max_tools", max_tools, 10_000),
            ("max_catalog_bytes", max_catalog_bytes, 16_777_216),
            ("max_tool_bytes", max_tool_bytes, 1_048_576),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
                raise ValueError(f"{name} must be an integer in [1, {maximum}]")
        self.max_tools = max_tools
        self.max_catalog_bytes = max_catalog_bytes
        self.max_tool_bytes = max_tool_bytes
        if deployment_epoch is not None and (
            not isinstance(deployment_epoch, str)
            or not deployment_epoch.strip()
            or len(deployment_epoch) > 128
        ):
            raise ValueError("deployment_epoch must be a non-empty string of at most 128 characters")
        # One stable identifier must be shared by every worker in a deployment.
        # The default remains process-unique for safe single-process restarts.
        self.deployment_epoch = deployment_epoch or uuid.uuid4().hex
        self.state_path = state_path
        self._items: dict[str, tuple[str, list[dict[str, Any]]]] = {}
        # Monotonic per-server generations prevent an A→B→A catalog change
        # from resurrecting an approval issued against the original A policy.
        self._revisions: dict[str, int] = {}
        self._epoch = 0
        # Protect catalog replacement and authorization-relevant reads.
        self._lock = threading.RLock()
        if self.state_path is not None:
            self._initialize_state()
    
    def _state_connect(self) -> sqlite3.Connection:
        assert self.state_path is not None
        db = sqlite3.connect(self.state_path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    def _initialize_state(self) -> None:
        """Rotate the durable epoch once per deployment, not once per worker.

        Every worker in a deployment must receive the same deployment_epoch.
        A new deployment identifier increments the shared epoch exactly once,
        invalidating approvals from the prior deployment without making workers
        invalidate one another during a rolling or concurrent startup.
        """
        with self._state_connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                "CREATE TABLE IF NOT EXISTS mcp_catalog_meta "
                "(singleton INTEGER PRIMARY KEY CHECK(singleton=1), epoch INTEGER NOT NULL, "
                "deployment_epoch TEXT NOT NULL DEFAULT '')"
            )
            columns = {row["name"] for row in db.execute(
                "PRAGMA table_info(mcp_catalog_meta)"
            ).fetchall()}
            if "deployment_epoch" not in columns:
                db.execute(
                    "ALTER TABLE mcp_catalog_meta ADD COLUMN deployment_epoch "
                    "TEXT NOT NULL DEFAULT ''"
                )
            db.execute(
                "CREATE TABLE IF NOT EXISTS mcp_catalog_generations "
                "(server_id TEXT PRIMARY KEY, digest TEXT NOT NULL, revision INTEGER NOT NULL)"
            )
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT OR IGNORE INTO mcp_catalog_meta"
                "(singleton, epoch, deployment_epoch) VALUES(1, 0, '')"
            )
            current = db.execute(
                "SELECT epoch, deployment_epoch FROM mcp_catalog_meta WHERE singleton=1"
            ).fetchone()
            if current["deployment_epoch"] != self.deployment_epoch:
                db.execute(
                    "UPDATE mcp_catalog_meta SET epoch=epoch+1, deployment_epoch=? "
                    "WHERE singleton=1",
                    (self.deployment_epoch,),
                )
            self._epoch = int(db.execute(
                "SELECT epoch FROM mcp_catalog_meta WHERE singleton=1"
            ).fetchone()["epoch"])
            db.execute("COMMIT")

    def _persistent_generation(self, server_id: str, digest: str) -> tuple[int, int]:
        """Return current (epoch, revision); reject a stale local catalog snapshot."""
        if self.state_path is None:
            return self._epoch, self._revisions[server_id]
        with self._state_connect() as db:
            meta = db.execute(
                "SELECT epoch FROM mcp_catalog_meta WHERE singleton=1"
            ).fetchone()
            row = db.execute(
                "SELECT digest, revision FROM mcp_catalog_generations WHERE server_id=?",
                (server_id,),
            ).fetchone()
        if meta is None or row is None or row["digest"] != digest:
            raise ValueError("MCP catalog changed in another process; refresh discovery")
        return int(meta["epoch"]), int(row["revision"])

    def _normalize(self, tools: Any, risk_overrides: dict[str, str] | None = None) -> list[dict[str, Any]]:
        if not isinstance(tools, (list, tuple)):
            raise ValueError("tool catalog must be a list")
        if len(tools) > self.max_tools:
            raise ValueError("MCP tool catalog exceeded the tool-count limit")
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        overrides = risk_overrides or {}
        total_bytes = 0
        for item in tools:
            if not isinstance(item, dict) and not hasattr(item, "model_dump"):
                raise ValueError("tool definition must be an object")
            if hasattr(item, "model_dump"):
                row = item.model_dump(mode="json", by_alias=True, exclude_none=True)
                _preflight_catalog_value(row, max_string_bytes=self.max_tool_bytes)
            else:
                _preflight_catalog_value(item, max_string_bytes=self.max_tool_bytes)
                row = copy.deepcopy(dict(item))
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
            # Enforce byte limits before schema traversal/validation: schema validators
            # can be expensive, so untrusted catalogs must be bounded first.
            try:
                encoded = json.dumps(
                    row, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
                ).encode("utf-8")
            except (TypeError, ValueError, RecursionError) as exc:
                raise ValueError(f"tool {name!r} is not a bounded JSON value") from exc
            if len(encoded) > self.max_tool_bytes:
                raise ValueError(f"MCP tool {name!r} exceeded the per-tool size limit")
            _reject_external_schema_references(schema, path=f"tool[{name}].inputSchema")
            try:
                Draft202012Validator.check_schema(schema)
            except Exception as exc:
                raise ValueError(f"tool {name!r} has an invalid input schema") from exc
            if schema.get("type") not in (None, "object"):
                raise ValueError(f"tool {name!r} input schema must describe an object")
            requested_risk = overrides.get(name, "write")
            if requested_risk not in {"read", "write", "consequential"}:
                raise ValueError(f"invalid operator risk classification for {name!r}")
            # Tool metadata and operator overrides must never downgrade an
            # action inferred to mutate external state. Overrides may raise risk.
            if _requires_consequential_approval(name, row.get("annotations")):
                row["_risk"] = "consequential"
            elif _requires_write_approval(name):
                row["_risk"] = "write" if requested_risk == "read" else requested_risk
            else:
                row["_risk"] = requested_risk
            encoded = json.dumps(
                row, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
            ).encode("utf-8")
            if len(encoded) > self.max_tool_bytes:
                raise ValueError(f"MCP tool {name!r} exceeded the per-tool size limit")
            total_bytes += len(encoded)
            if total_bytes > self.max_catalog_bytes:
                raise ValueError("MCP tool catalog exceeded the aggregate size limit")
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
        if len(encoded.encode("utf-8")) > self.max_catalog_bytes:
            raise ValueError("MCP tool catalog exceeded the aggregate size limit")
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with self._lock:
            if self.state_path is None:
                changed = server_id not in self._items or self._items[server_id][0] != digest
                if changed:
                    self._revisions[server_id] = self._revisions.get(server_id, 0) + 1
            else:
                with self._state_connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    prior = db.execute(
                        "SELECT digest, revision FROM mcp_catalog_generations WHERE server_id=?",
                        (server_id,),
                    ).fetchone()
                    changed = prior is None or prior["digest"] != digest
                    revision = 1 if prior is None else int(prior["revision"]) + int(changed)
                    db.execute(
                        "INSERT INTO mcp_catalog_generations(server_id,digest,revision) VALUES(?,?,?) "
                        "ON CONFLICT(server_id) DO UPDATE SET digest=excluded.digest, revision=excluded.revision",
                        (server_id, digest, revision),
                    )
                    db.execute("COMMIT")
                    self._revisions[server_id] = revision
            self._items[server_id] = (digest, rows)
            return changed

    def _policy_fingerprint(self, server_id: str, content_digest: str) -> str:
        if self.state_path is None:
            epoch, revision = self._epoch, self._revisions[server_id]
        else:
            epoch, revision = self._persistent_generation(server_id, content_digest)
        material = json.dumps(
            {"content": content_digest, "epoch": epoch, "revision": revision},
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(material).hexdigest()

    def fingerprint(self, server_id: str) -> str:
        """Return a revision-bound policy fingerprint for approval tickets.

        Content-identical refreshes keep the generation. Any actual catalog
        change advances it, so reverting to older content cannot revive tickets.
        """
        with self._lock:
            try:
                digest = self._items[server_id][0]
                return self._policy_fingerprint(server_id, digest)
            except KeyError as exc:
                raise ValueError(f"unknown MCP server catalog {server_id!r}") from exc

    def get(self, server_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._items.get(server_id, ("", []))[1])

    def find(self, server_id: str, tool_name: str) -> dict[str, Any] | None:
        with self._lock:
            return next((copy.deepcopy(x) for x in self._items.get(server_id, ("", []))[1] if x.get("name") == tool_name), None)

    def snapshot(self, server_id: str, tool_name: str) -> tuple[str, dict[str, Any]] | None:
        """Atomically capture a catalog fingerprint and detached tool definition."""
        with self._lock:
            item = self._items.get(server_id)
            if item is None:
                return None
            tool = next((row for row in item[1] if row.get("name") == tool_name), None)
            if tool is None:
                return None
            return self._policy_fingerprint(server_id, item[0]), copy.deepcopy(tool)

    def validate_arguments(self, server_id: str, tool_name: str, arguments: Any) -> dict[str, Any]:
        """Validate untrusted model-supplied arguments; this is not authorization."""
        tool = self.find(server_id, tool_name)
        if tool is None:
            raise ValueError(f"unknown MCP tool {tool_name!r} on server {server_id!r}")
        return self.validate_tool_arguments(tool, tool_name, arguments)

    @staticmethod
    def validate_tool_arguments(tool: dict[str, Any], tool_name: str, arguments: Any) -> dict[str, Any]:
        """Validate against a detached definition captured with its fingerprint."""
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
