"""Fail-closed invocation boundary joining catalog validation and local policy.

Transport implementations are injected; this module never interprets server metadata
as authorization and never retries writes automatically.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Protocol

from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.policy import (
    Decision,
    ToolGrant,
    ToolRequest,
    approval_matches,
    evaluate,
    untrusted_text,
)


class MCPTransport(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


@dataclass(frozen=True, slots=True)
class Invocation:
    decision: Decision
    result: Any | None = None
    reason: str = ""


class MCPHost:
    """One invocation path for MCP adapters; caller supplies current local grant.

    Approval tokens are single-use within this host process. A token is consumed
    immediately before dispatch, so an ambiguous transport failure requires a fresh
    human approval rather than risking a duplicate external write. Durable approval
    storage and cross-process coordination belong in the persistence layer.
    """

    def __init__(self, catalog: CatalogCache, max_result_bytes: int = 256_000) -> None:
        if max_result_bytes < 1:
            raise ValueError("max_result_bytes must be positive")
        self._catalog = catalog
        self._max_result_bytes = max_result_bytes
        self._approval_lock = asyncio.Lock()
        self._consumed_approvals: set[str] = set()
        self._max_consumed_approvals = 100_000

    async def _consume_approval(self, digest: str) -> bool:
        async with self._approval_lock:
            if digest in self._consumed_approvals:
                return False
            if len(self._consumed_approvals) >= self._max_consumed_approvals:
                return False
            self._consumed_approvals.add(digest)
            return True

    async def invoke(
        self,
        *,
        server_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        grant: ToolGrant | None,
        transport: MCPTransport,
        approved_digest: str | None = None,
    ) -> Invocation:
        request = ToolRequest(server_id, tool_name, arguments)
        # Validate against the latest cached server schema before policy evaluation.
        self._catalog.validate_arguments(server_id, tool_name, arguments)
        policy = evaluate(request, grant)
        if policy.decision is Decision.DENY:
            return Invocation(Decision.DENY, reason=policy.reason)
        if policy.decision is Decision.REQUIRE_APPROVAL:
            if not approval_matches(request, approved_digest):
                return Invocation(Decision.REQUIRE_APPROVAL, reason=policy.reason)
            assert approved_digest is not None
            if not await self._consume_approval(approved_digest):
                return Invocation(
                    Decision.REQUIRE_APPROVAL,
                    reason="Approval was already consumed or the in-memory approval budget is full.",
                )

        # Do not automatically retry: a timeout may occur after a remote write committed.
        raw = await transport.call_tool(tool_name, arguments)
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
