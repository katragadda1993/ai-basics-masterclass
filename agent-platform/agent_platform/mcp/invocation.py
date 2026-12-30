from __future__ import annotations

import asyncio
import contextvars
import math
import uuid
import warnings
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from .approval_store import SQLiteApprovalStore
from .catalog import CatalogCache


class ToolConnection(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


# Grant providers are an external trust boundary. Accept object here so runtime
# enforcement, not a misleading annotation, defines the authorization contract.
GrantCheck = Callable[[str, str, str, str], object]
AuditSink = Callable[[dict[str, Any]], Awaitable[None]]
_AuditContext = contextvars.ContextVar[tuple[str, int] | None]("mcp_audit_context", default=None)


class _GrantRevoked(PermissionError):
    """Distinguish local authorization denial from transport PermissionError."""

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
        if (
            isinstance(tool_timeout_seconds, bool)
            or not isinstance(tool_timeout_seconds, (int, float))
            or not math.isfinite(tool_timeout_seconds)
            or not 0 < tool_timeout_seconds <= 300
        ):
            raise ValueError("tool_timeout_seconds must be finite and in (0, 300]")
        self.catalog = catalog
        self.approvals = approvals
        self.connection_for = connection_for
        self.grant_check = grant_check
        self.authenticate = authenticate
        self.audit = audit
        self.tool_timeout_seconds = tool_timeout_seconds

    def _has_grant(self, operator_id: str, server_id: str, tool_name: str, risk: str) -> bool:
        """Treat only the literal boolean True as an affirmative authorization."""
        return self.grant_check(operator_id, server_id, tool_name, risk) is True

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
        snapshot = self.catalog.snapshot(server_id, tool_name)
        if snapshot is None:
            raise PermissionError("unknown tool")
        # Fingerprint and schema are captured under one catalog lock.
        policy_hash, tool = snapshot
        risk = tool["_risk"]
        validated = self.catalog.validate_tool_arguments(tool, tool_name, arguments)
        if not self._has_grant(operator_id, server_id, tool_name, risk):
            raise PermissionError("operator has no grant for this tool and risk")
        if risk == "read":
            return None
        return self.approvals.issue(
            operator_id,
            server_id,
            tool_name,
            validated,
            policy_hash=policy_hash,
        )

    async def invoke(
        self,
        operator_credential: str,
        server_id: str,
        tool_name: str,
        arguments: Any,
        *,
        approval_ticket: str | None = None,
        operation_id: str | None = None,
    ) -> Any:
        """Invoke one tool with stable audit correlation across its lifecycle.

        Callers that retry an audit persistence operation may reuse operation_id.
        A new tool invocation must use a new operation_id; this identifier does
        not make the remote MCP tool itself idempotent.
        """
        if operation_id is None:
            operation_id = uuid.uuid4().hex
        if not isinstance(operation_id, str) or not operation_id.strip() or len(operation_id) > 256:
            raise ValueError("operation_id must be a non-empty string of at most 256 characters")
        token = _AuditContext.set((operation_id, 0))
        try:
            return await self._invoke(
                operator_credential, server_id, tool_name, arguments,
                approval_ticket=approval_ticket,
            )
        finally:
            _AuditContext.reset(token)

    async def _invoke(
        self,
        operator_credential: str,
        server_id: str,
        tool_name: str,
        arguments: Any,
        *,
        approval_ticket: str | None = None,
    ) -> Any:
        operator_id = self._operator(operator_credential)
        snapshot = self.catalog.snapshot(server_id, tool_name)
        if snapshot is None:
            raise PermissionError("unknown tool")
        # Fingerprint and schema are captured under one catalog lock.
        policy_hash, tool = snapshot
        risk = tool["_risk"]
        validated = self.catalog.validate_tool_arguments(tool, tool_name, arguments)
        if not self._has_grant(operator_id, server_id, tool_name, risk):
            await self._record("denied", server_id, tool_name, risk)
            raise PermissionError("operator has no grant for this tool and risk")
        if risk != "read":
            if approval_ticket is None:
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("a valid, unexpired approval is required")
            # Record an attempt, not an authorization: approval has not yet
            # been verified or consumed. This keeps audit semantics truthful.
            await self._record(
                "write_intent", server_id, tool_name, risk, required=True
            )
            # Re-check the exact policy and schema after the awaited audit write.
            current_snapshot = self.catalog.snapshot(server_id, tool_name)
            current_tool = current_snapshot[1] if current_snapshot is not None else None
            if (
                current_snapshot is None
                or current_snapshot[0] != policy_hash
                or current_tool.get("_risk") != risk
            ):
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog policy changed; a fresh approval is required")
            try:
                current_arguments = self.catalog.validate_tool_arguments(
                    current_tool, tool_name, arguments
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
            # This durable event is emitted only after the exact approval was
            # consumed. If it fails, do not dispatch; the ticket stays spent.
            await self._record(
                "write_authorized", server_id, tool_name, risk, required=True
            )
            # The audit await above is another concurrency boundary. Re-check
            # policy/schema after it, so a catalog refresh cannot race dispatch.
            final_snapshot = self.catalog.snapshot(server_id, tool_name)
            final_tool = final_snapshot[1] if final_snapshot is not None else None
            if (
                final_snapshot is None
                or final_snapshot[0] != policy_hash
                or final_tool.get("_risk") != risk
            ):
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog policy changed; a fresh approval is required")
            try:
                final_arguments = self.catalog.validate_tool_arguments(
                    final_tool, tool_name, arguments
                )
            except ValueError:
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog schema changed; a fresh approval is required") from None
            if final_arguments != current_arguments:
                await self._record("approval_denied", server_id, tool_name, risk)
                raise PermissionError("catalog arguments changed; a fresh approval is required")
            validated = final_arguments
            tool = final_tool

        # Write-intent and authorization audit operations await external storage.
        # Re-check the operator grant after those awaits, immediately before
        # resolving/dispatching the transport, so a revoked grant cannot be used
        # through a stale approval ticket.
        if not self._has_grant(operator_id, server_id, tool_name, risk):
            await self._record("denied", server_id, tool_name, risk)
            raise PermissionError("operator grant was revoked before dispatch")

        try:
            # Resolve the transport inside the guarded region: connector startup,
            # reconnect and lookup failures must be visible in the audit trail.
            connection = self.connection_for(server_id)

            async def dispatch_if_still_granted() -> Any:
                # wait_for schedules this coroutine. Recheck inside the scheduled
                # task, immediately before entering the transport coroutine, so a
                # revocation between lookup and task start cannot use stale auth.
                if not self._has_grant(operator_id, server_id, tool_name, risk):
                    raise _GrantRevoked("operator grant was revoked before transport dispatch")
                schema_aware_call = getattr(connection, "call_tool_with_schema", None)
                if callable(schema_aware_call):
                    call = schema_aware_call(
                        tool_name, validated, input_schema=tool["inputSchema"]
                    )
                else:
                    call = connection.call_tool(tool_name, validated)
                return await call

            result = await asyncio.wait_for(
                dispatch_if_still_granted(),
                timeout=self.tool_timeout_seconds,
            )
        except _GrantRevoked:
            await self._record("denied", server_id, tool_name, risk)
            raise
        except TimeoutError:
            await self._record(
                "timed_out", server_id, tool_name, risk,
                side_effect_status="unknown" if risk != "read" else "not_applicable",
            )
            raise
        except asyncio.CancelledError:
            await self._record_terminal(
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
        # Once the remote call returns, cancellation must not interrupt the
        # durable completion audit. Otherwise the side effect may have happened
        # while the caller sees cancellation and the audit trail says nothing.
        await self._record_completion(
            server_id, tool_name, risk,
            side_effect_status="completed" if risk != "read" else "not_applicable",
        )
        return result

    async def _record_terminal(
        self,
        outcome: str,
        server_id: str,
        tool_name: str,
        risk: str,
        *,
        side_effect_status: str,
    ) -> None:
        """Finish auditing a dispatched operation despite repeated caller cancellation.

        Once dispatch has started, a cancellation cannot establish whether a
        remote side effect occurred. Keep the audit write alive until it reaches
        a terminal state, then let the original cancellation propagate.
        """
        audit_task = asyncio.create_task(
            self._record(
                outcome, server_id, tool_name, risk,
                side_effect_status=side_effect_status,
            )
        )
        while not audit_task.done():
            try:
                await asyncio.shield(audit_task)
            except asyncio.CancelledError:
                # Repeated cancellation must not erase the only record of an
                # operation whose remote outcome may be unknown.
                continue
        try:
            audit_task.result()
        except asyncio.CancelledError:
            # The audit coroutine itself may be cancelled (for example by a
            # shutdown supervisor). Do not let that replace the original
            # transport cancellation, but make the missing terminal record
            # visible. The remote outcome remains unknown.
            warnings.warn(
                "MCP terminal audit task was cancelled; outcome record may be missing",
                RuntimeWarning,
            )

    async def _record_completion(
        self,
        server_id: str,
        tool_name: str,
        risk: str,
        *,
        side_effect_status: str,
    ) -> None:
        audit_task = asyncio.create_task(
            self._record(
                "succeeded", server_id, tool_name, risk,
                side_effect_status=side_effect_status,
            )
        )
        cancellation_requested = False
        while not audit_task.done():
            try:
                await asyncio.shield(audit_task)
            except asyncio.CancelledError:
                # Repeated caller cancellation must not abandon an audit task
                # after the remote operation has already returned successfully.
                # Keep waiting; propagate cancellation only after the audit
                # task has reached a terminal state.
                cancellation_requested = True
        # The remote operation has already completed. A completion-audit outage
        # must not turn success into an apparent tool failure: callers may retry
        # and duplicate an irreversible side effect. Keep the warning visible,
        # preserve the result, and rely on the consumed approval plus the earlier
        # durable write_authorized event to prevent replay of this ticket.
        try:
            audit_task.result()
        except asyncio.CancelledError:
            # The audit worker itself may be cancelled by application shutdown.
            # The remote operation has already succeeded, so preserve its result
            # rather than inviting a duplicate retry. The missing event remains
            # an observable operational warning.
            warnings.warn(
                "MCP completion audit task was cancelled after dispatch; outcome record may be missing",
                RuntimeWarning,
            )
        except Exception as exc:
            warnings.warn(
                f"MCP completion audit unavailable after dispatch ({type(exc).__name__})",
                RuntimeWarning,
            )
        if cancellation_requested:
            raise asyncio.CancelledError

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
        context = _AuditContext.get()
        if context is not None:
            operation_id, sequence = context
            event["operation_id"] = operation_id
            event["event_id"] = uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"agent-platform:mcp-audit:{operation_id}:{sequence}",
            ).hex
            _AuditContext.set((operation_id, sequence + 1))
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