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
IdentityResolver = Callable[[str], str | None]


class MCPInvocationGate:
    """Fail-closed invocation boundary for authenticated, explicitly granted tools."""

    def __init__(
        self,
        catalog: CatalogCache,
        approvals: SQLiteApprovalStore,
        connection_for: ConnectionLookup,
        grant_check: GrantCheck,
        authenticate: IdentityResolver,
        audit: AuditSink | None = None,
        tool_timeout_seconds: float = 60.0,
    ) -> None:
        if tool_timeout_seconds <= 0:
            raise ValueError("tool_timeout_seconds must be positive")
        self.catalog = catalog
        self.approvals = approvals
        self.connection_for = connection_for
        self.grant_check = grant_check
        self.authenticate = authenticate
        self.audit = audit
        self.tool_timeout_seconds = tool_timeout_seconds

    def _operator(self, credential: str) -> str:
        if not isinstance(credential, str) or not credential:
            raise PermissionError("authenticated operator credential required")
        subject = self.authenticate(credential)
        if not isinstance(subject, str) or not subject.strip():
            raise PermissionError("operator authentication failed")
        return subject

    def prepare(
        self, operator_credential: str, server_id: str, tool_name: str, arguments: Any
    ) -> str | None:
        operator_id = self._operator(operator_credential)
        tool = self.catalog.find(server_id, tool_name)
        if tool is None:
            raise PermissionError("unknown tool")
        # Snapshot the catalog policy before the awaited write-intent audit.
        # Catalog discovery or operator policy may change while that I/O waits.
        policy_hash = self.catalog.fingerprint(server_id)
        risk = tool["_risk"]
        validated = self.catalog.validate_arguments(server_id, tool_name, arguments)
        if not self.grant_check(operator_id, server_id, tool_name, risk):
            raise PermissionError("operator has no grant for this tool and risk")
        if risk == "read":
            return None
        return self.approvals.issue(
            operator_id,
            server_id,
            tool_name,
            validated,
            policy_hash=self.catalog.fingerprint(server_id),
        )

    async def invoke(
        self,
        operator_credential: str,
        server_id: str,
        tool_name: str,
        arguments: Any,
        *,
        approval_ticket: str | None = None,
    ) -> Any:
        operator_id = self._operator(operator_credential)
        tool = self.catalog.find(server_id, tool_name)
        if tool is None:
            raise PermissionError("unknown tool")
        # Snapshot policy before the awaited write-intent audit.
        policy_hash = self.catalog.fingerprint(server_id)
        risk = tool["_risk"]
        validated = self.catalog.validate_arguments(server_id, tool_name, arguments)
        if not self.grant_check(operator_id, server_id, tool_name, risk):
            await self._record("denied", server_id, tool_name, risk)
            raise PermissionError("operator has no grant for this tool and risk")
        if risk != "read":
            if approval_ticket is None:
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("a valid, unexpired approval is required")
            # Persist the intent before consuming approval or resolving a transport.
            # A missing or failing audit sink must never silently authorize a write.
            await self._record(
                "write_authorized", server_id, tool_name, risk, required=True
            )
            # Re-check the exact policy and schema after the awaited audit
            # write. Otherwise a catalog update during that await could cause
            # old-validated arguments to consume an approval under a new hash.
            current_tool = self.catalog.find(server_id, tool_name)
            if (
                current_tool is None
                or self.catalog.fingerprint(server_id) != policy_hash
                or current_tool.get("_risk") != risk
            ):
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog policy changed; a fresh approval is required")
            try:
                current_arguments = self.catalog.validate_arguments(
                    server_id, tool_name, arguments
                )
            except ValueError:
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog schema changed; a fresh approval is required") from None
            if current_arguments != validated:
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog arguments changed; a fresh approval is required")
            if not self.approvals.consume(
                approval_ticket,
                operator_id,
                server_id,
                tool_name,
                current_arguments,
                policy_hash=policy_hash,
            ):
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("a valid, unexpired approval is required")

        connection = self.connection_for(server_id)
        try:
            schema_aware_call = getattr(connection, "call_tool_with_schema", None)
            if callable(schema_aware_call):
                call = schema_aware_call(
                    tool_name, validated, input_schema=tool["inputSchema"]
                )
            else:
                call = connection.call_tool(tool_name, validated)
            result = await asyncio.wait_for(
                call,
                timeout=self.tool_timeout_seconds,
            )
        except TimeoutError:
            await self._record(
                "timed_out", server_id, tool_name, risk,
                side_effect_status="unknown" if risk != "read" else "not_applicable",
            )
            raise
        except asyncio.CancelledError:
            await self._record(
                "cancelled", server_id, tool_name, risk,
                side_effect_status="unknown" if risk != "read" else "not_applicable",
            )
            raise
        except Exception:
            await self._record(
                "failed", server_id, tool_name, risk,
                side_effect_status="unknown" if risk != "read" else "not_applicable",
            )
            raise
        await self._record(
            "succeeded", server_id, tool_name, risk,
            side_effect_status="completed" if risk != "read" else "not_applicable",
        )
        return result

    async def _record(
        self,
        outcome: str,
        server_id: str,
        tool_name: str,
        risk: str,
        *,
        required: bool = False,
        side_effect_status: str | None = None,
    ) -> None:
        if self.audit is None:
            if required:
                raise PermissionError("durable audit sink required before MCP write")
            return
        event = {
            "outcome": outcome,
            "server_id": server_id,
            "tool_name": tool_name,
            "risk": risk,
        }
        if side_effect_status is not None:
            event["side_effect_status"] = side_effect_status
        try:
            await self.audit(event)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if required:
                raise PermissionError("audit sink unavailable; MCP write blocked") from exc
            warnings.warn(
                f"MCP audit sink unavailable ({type(exc).__name__})",
                RuntimeWarning,
            )
