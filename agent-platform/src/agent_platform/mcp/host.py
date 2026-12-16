"""Fail-closed invocation boundary joining catalog validation and local policy."""
from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any, Protocol

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.policy import Decision, ToolGrant, ToolRequest, evaluate, request_digest, untrusted_text


class MCPTransport(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


class ApprovalStore(Protocol):
    """Synchronous local ledger; implementations must consume atomically."""
    def issue(self, ticket: str, digest: str, expires_at: float, *, limit: int) -> bool: ...
    def consume(self, ticket: str, digest: str, now: float) -> bool: ...
    def approve(self, ticket: str, now: float) -> bool: ...
    def reject(self, ticket: str, now: float) -> bool: ...


@dataclass(frozen=True, slots=True)
class Invocation:
    decision: Decision
    result: Any | None = None
    reason: str = ""
    approval_id: str | None = None


class MCPHost:
    """One invocation path; tickets are opaque, exact-request-bound and single-use.

    Inject SQLiteApprovalStore for restart-safe, cross-process consumption. The
    default in-memory ledger is intentionally process-local. Tickets are consumed
    before dispatch; ambiguous remote failures always require fresh approval.
    """

    def __init__(
        self,
        catalog: CatalogCache,
        max_result_bytes: int = 256_000,
        approval_ttl_seconds: float = 300.0,
        approval_store: ApprovalStore | None = None,
        max_argument_bytes: int = 256_000,
    ) -> None:
        if max_result_bytes < 1:
            raise ValueError("max_result_bytes must be positive")
        if max_argument_bytes < 1:
            raise ValueError("max_argument_bytes must be positive")
        if not 1.0 <= approval_ttl_seconds <= 86_400.0:
            raise ValueError("approval_ttl_seconds must be between 1 second and 24 hours")
        self._catalog = catalog
        self._max_result_bytes = max_result_bytes
        self._max_argument_bytes = max_argument_bytes
        self._approval_ttl_seconds = approval_ttl_seconds
        self._approval_store = approval_store
        self._approval_lock = asyncio.Lock()
        self._pending_approvals: dict[str, tuple[str, float, bool]] = {}
        self._max_pending_approvals = 10_000

    async def _issue_approval(self, digest: str) -> str | None:
        ticket = secrets.token_urlsafe(32)
        if self._approval_store is not None:
            accepted = self._approval_store.issue(
                ticket, digest, time.time() + self._approval_ttl_seconds,
                limit=self._max_pending_approvals,
            )
            return ticket if accepted else None
        async with self._approval_lock:
            now = time.monotonic()
            self._pending_approvals = {
                key: value for key, value in self._pending_approvals.items() if value[1] > now
            }
            if len(self._pending_approvals) >= self._max_pending_approvals:
                return None
            self._pending_approvals[ticket] = (digest, now + self._approval_ttl_seconds, False)
            return ticket

    async def approve(self, approval_id: str) -> bool:
        """Record an explicit operator decision; ticket possession alone is insufficient."""
        if not approval_id:
            return False
        if self._approval_store is not None:
            return self._approval_store.approve(approval_id, time.time())
        async with self._approval_lock:
            stored = self._pending_approvals.get(approval_id)
            if stored is None or stored[1] <= time.monotonic() or stored[2]:
                return False
            self._pending_approvals[approval_id] = (stored[0], stored[1], True)
            return True

    async def reject(self, approval_id: str) -> bool:
        """Reject one pending approval request."""
        if not approval_id:
            return False
        if self._approval_store is not None:
            return self._approval_store.reject(approval_id, time.time())
        async with self._approval_lock:
            stored = self._pending_approvals.pop(approval_id, None)
            return bool(stored and stored[1] > time.monotonic() and not stored[2])

    async def _consume_approval(self, ticket: str, digest: str) -> bool:
        if self._approval_store is not None:
            return self._approval_store.consume(ticket, digest, time.time())
        async with self._approval_lock:
            stored = self._pending_approvals.pop(ticket, None)
            if stored is None or stored[1] <= time.monotonic() or not stored[2]:
                return False
            return secrets.compare_digest(stored[0], digest)

    async def invoke(
        self,
        *,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        grant: ToolGrant | None,
        transport: MCPTransport,
        approval_id: str | None = None,
    ) -> Invocation:
        # Snapshot caller-controlled input before validation, approval hashing, or
        # any await. This prevents mutation between approval and dispatch.
        if not isinstance(arguments, dict):
            raise ValueError("MCP tool arguments must be an object")
        try:
            encoded_arguments = json.dumps(
                arguments, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("MCP tool arguments must contain only bounded-depth JSON values") from exc
        if len(encoded_arguments) > self._max_argument_bytes:
            raise ValueError("MCP tool arguments exceed configured size limit")
        try:
            stable_arguments = json.loads(encoded_arguments)
        except (ValueError, RecursionError) as exc:
            raise ValueError("MCP tool arguments exceed JSON parser limits") from exc
        request = ToolRequest(server_id, tool_name, stable_arguments)
        self._catalog.validate_arguments(server_id, tool_name, stable_arguments)
        policy = evaluate(request, grant)
        snapshot = self._catalog.get(server_id)
        if snapshot is None:
            raise KeyError(f"No catalog is cached for server {server_id!r}")
        # Bind approval to the exact catalog version and locally assigned risk.
        # If a server changes its schema between review and dispatch, the old
        # approval cannot authorize the new capability definition.
        approval_digest = hashlib.sha256(
            f"{request_digest(request)}:{snapshot.fingerprint}:{grant.risk.value if grant else 'none'}".encode("utf-8")
        ).hexdigest()
        if policy.decision is Decision.DENY:
            return Invocation(Decision.DENY, reason=policy.reason)
        if policy.decision is Decision.REQUIRE_APPROVAL:
            digest = approval_digest
            if approval_id is None:
                ticket = await self._issue_approval(digest)
                if ticket is None:
                    return Invocation(
                        Decision.REQUIRE_APPROVAL,
                        reason="Approval queue is full; retry after pending approvals are cleared.",
                    )
                return Invocation(Decision.REQUIRE_APPROVAL, reason=policy.reason, approval_id=ticket)
            if not await self._consume_approval(approval_id, digest):
                return Invocation(
                    Decision.REQUIRE_APPROVAL,
                    reason="Approval is invalid, expired, already consumed, or bound to different arguments.",
                )

        # Approval consumption may await a durable store. Re-read the catalog
        # afterwards: a server refresh during that await must invalidate the
        # approval rather than dispatch against a capability definition the
        # operator did not review.
        current = self._catalog.get(server_id)
        if current is None or current.fingerprint != snapshot.fingerprint:
            return Invocation(
                Decision.REQUIRE_APPROVAL,
                reason="MCP catalog changed while approval was being checked; review the current tool definition and approve again.",
            )
        self._catalog.validate_arguments(server_id, tool_name, stable_arguments)

        # No automatic retry: a timeout may happen after a remote write committed.
        raw = await transport.call_tool(tool_name, stable_arguments)
        try:
            encoded = json.dumps(
                raw, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("MCP server returned a non-JSON result") from exc
        if len(encoded) > self._max_result_bytes:
            raise ValueError("MCP result exceeds configured size limit")
        if isinstance(raw, dict) and isinstance(raw.get("content"), list):
            for item in raw["content"]:
                if isinstance(item, dict) and item.get("type") == "text":
                    untrusted_text(item.get("text"))
        return Invocation(Decision.ALLOW, result=raw, reason="Invocation completed.")
