from __future__ import annotations

import asyncio
import warnings
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from .approval_store import SQLiteApprovalStore
from .catalog import CatalogCache


class ToolConnection(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


GrantCheck = Callable[[str, str, str, str], bool]
AuditSink = Callable[[dict[str, Any]], Awaitable[None]]
ConnectionLookup = Callable[[str], ToolConnection]


class MCPInvocationGate:
    """Shared fail-closed invocation boundary for native and MCP-discovered tools.

    Grants are operator-owned and exact to server/tool/risk. Non-read operations
    require a prior approval ticket bound to canonical arguments. The ticket is
    consumed before the external call, so retries cannot replay it.
    """

    def __init__(
        self,
        catalog: CatalogCache,
        approvals: SQLiteApprovalStore,
        connection_for: ConnectionLookup,
        grant_check: GrantCheck,
        audit: AuditSink | None = None,
    ) -> None:
        self.catalog = catalog
        self.approvals = approvals
        self.connection_for = connection_for
        self.grant_check = grant_check
        self.audit = audit

    def prepare(
        self, operator_id: str, server_id: str, tool_name: str, arguments: Any
    ) -> str | None:
        tool = self.catalog.find(server_id, tool_name)
        if tool is None:
            raise PermissionError("unknown tool")
        risk = tool["_risk"]
        validated = self.catalog.validate_arguments(server_id, tool_name, arguments)
        if not self.grant_check(operator_id, server_id, tool_name, risk):
            raise PermissionError("operator has no grant for this tool and risk")
        if risk == "read":
            return None
        return self.approvals.issue(operator_id, server_id, tool_name, validated)

    async def invoke(
        self,
        operator_id: str,
        server_id: str,
        tool_name: str,
        arguments: Any,
        *,
        approval_ticket: str | None = None,
    ) -> Any:
        tool = self.catalog.find(server_id, tool_name)
        if tool is None:
            raise PermissionError("unknown tool")
        risk = tool["_risk"]
        validated = self.catalog.validate_arguments(server_id, tool_name, arguments)
        if not self.grant_check(operator_id, server_id, tool_name, risk):
            await self._record("denied", server_id, tool_name, risk)
            raise PermissionError("operator has no grant for this tool and risk")
        if risk != "read":
            if approval_ticket is None or not self.approvals.consume(
                approval_ticket, operator_id, server_id, tool_name, validated
            ):
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("a valid, unexpired approval is required")

        # Resolve only after all local validation and authorization checks.
        connection = self.connection_for(server_id)
        try:
            result = await connection.call_tool(tool_name, validated)
        except asyncio.CancelledError:
            await self._record("cancelled", server_id, tool_name, risk)
            raise
        except Exception:
            await self._record("failed", server_id, tool_name, risk)
            raise
        await self._record("succeeded", server_id, tool_name, risk)
        return result

    async def _record(self, outcome: str, server_id: str, tool_name: str, risk: str) -> None:
        if self.audit is None:
            return
        event = {"outcome": outcome, "server_id": server_id, "tool_name": tool_name, "risk": risk}
        try:
            await self.audit(event)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            warnings.warn(f"MCP audit sink unavailable ({type(exc).__name__})", RuntimeWarning)
