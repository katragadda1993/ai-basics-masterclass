from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Protocol
from .approval_store import SQLiteApprovalStore
from .catalog import CatalogCache
from .policy import Decision, ToolGrant, ToolRisk

class ToolTransport(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...

@dataclass(frozen=True, slots=True)
class Invocation:
    decision: Decision
    approval_id: str | None = None
    result: Any = None
    reason: str | None = None

class MCPHost:
    def __init__(self, catalog: CatalogCache, *, approval_store: SQLiteApprovalStore) -> None:
        self.catalog = catalog
        self.approval_store = approval_store

    @staticmethod
    def _risk(tool: dict[str, Any]) -> ToolRisk:
        # Server annotations are untrusted hints, never authorization grants.
        hints = tool.get("annotations") or {}
        if hints.get("destructiveHint") is True or hints.get("openWorldHint") is True:
            return ToolRisk.CONSEQUENTIAL
        if hints.get("readOnlyHint") is True:
            return ToolRisk.READ
        return ToolRisk.WRITE

    async def invoke(self, *, server_id: str, tool_name: str, arguments: dict[str, Any],
                     grant: ToolGrant | None, transport: ToolTransport,
                     approval_id: str | None = None) -> Invocation:
        tool = self.catalog.find(server_id, tool_name)
        if tool is None:
            return Invocation(Decision.DENY, reason="tool is not in the connected server catalog")
        if not isinstance(arguments, dict):
            return Invocation(Decision.DENY, reason="tool arguments must be an object")
        schema = tool.get("inputSchema") or {"type": "object"}
        try:
            from jsonschema import Draft202012Validator
            errors = list(Draft202012Validator(schema).iter_errors(arguments))
        except ImportError:
            return Invocation(Decision.DENY, reason="JSON Schema validation dependency is unavailable")
        except Exception:
            return Invocation(Decision.DENY, reason="tool schema is invalid")
        if errors:
            return Invocation(Decision.DENY, reason="tool arguments do not match the advertised schema")
        risk = self._risk(tool)
        if grant is None or not grant.permits(server_id, tool_name, risk):
            return Invocation(Decision.DENY, reason="no matching least-privilege tool grant")
        if risk is ToolRisk.READ:
            try:
                return Invocation(Decision.ALLOW, result=await transport.call_tool(tool_name, arguments))
            except Exception:
                return Invocation(Decision.DENY, reason="tool invocation failed")
        if approval_id is None:
            return Invocation(Decision.REQUIRE_APPROVAL,
                              approval_id=self.approval_store.issue(server_id, tool_name, arguments))
        if not self.approval_store.consume(approval_id, server_id, tool_name, arguments):
            return Invocation(Decision.REQUIRE_APPROVAL,
                              reason="approval missing, expired, mismatched or already consumed")
        try:
            return Invocation(Decision.ALLOW, result=await transport.call_tool(tool_name, arguments))
        except Exception:
            return Invocation(Decision.DENY, reason="tool invocation failed")

    async def approve(self, approval_id: str) -> bool:
        return self.approval_store.approve(approval_id)
