"""Unified permission and approval gate for native and MCP tool dispatch.

The caller must supply an operator identity derived from its authenticated
session. Tool metadata and arguments are untrusted; authorization is enforced
here, outside model orchestration.
"""
from __future__ import annotations

import asyncio
import inspect
import warnings
from enum import Enum
from typing import Any, Awaitable, Callable, Mapping

from .authenticated_approval import AuthenticatedApprovalStore, ApprovalDenied


class ToolRisk(str, Enum):
    READ_ONLY = "read_only"
    WRITE = "write"
    CONSEQUENTIAL = "consequential"


class DispatchDenied(PermissionError):
    """The operator lacks a grant or a valid one-time approval."""


GrantChecker = Callable[[str, str, str, ToolRisk], bool]
AuditSink = Callable[[Mapping[str, Any]], None]


async def secure_dispatch(
    *,
    approvals: AuthenticatedApprovalStore,
    operator_id: str,
    server_id: str,
    tool_name: str,
    arguments: Any,
    risk: ToolRisk,
    approval_ticket: str | None,
    has_grant: GrantChecker,
    invoke: Callable[[Any], Any | Awaitable[Any]],
    audit: AuditSink | None = None,
) -> Any:
    """Authorize and invoke one tool operation.

    Read-only actions still require an explicit grant. Writes and consequential
    actions additionally require a single-use ticket bound to this exact call.
    The ticket is consumed immediately before invocation to minimize the
    approval-to-dispatch window. Failures are audited without argument values.
    """
    if not all(isinstance(value, str) and value.strip() for value in
               (operator_id, server_id, tool_name)):
        raise DispatchDenied("dispatch denied")

    def record(outcome: str) -> None:
        if audit is not None:
            audit({
                "operator_id": operator_id,
                "server_id": server_id,
                "tool_name": tool_name,
                "risk": risk.value,
                "outcome": outcome,
            })

    def record_best_effort(outcome: str) -> None:
        """Preserve the tool outcome while making audit loss observable.

        Turning a completed side effect into a dispatch failure invites unsafe
        retries. Operators should alert on this warning and repair audit storage.
        """
        try:
            record(outcome)
        except Exception:
            warnings.warn(
                f"Audit sink failed while recording dispatch outcome: {outcome}",
                RuntimeWarning,
                stacklevel=2,
            )

    try:
        # Grants are tool-scoped, not merely server-scoped.
        if not has_grant(operator_id, server_id, tool_name, risk):
            raise DispatchDenied("dispatch denied")
        if risk is not ToolRisk.READ_ONLY:
            if not approval_ticket:
                raise DispatchDenied("approval required")
            approvals.consume(
                approval_ticket,
                operator_id=operator_id,
                server_id=server_id,
                tool_name=tool_name,
                arguments=arguments,
            )
        result = invoke(arguments)
        if inspect.isawaitable(result):
            result = await result
        record_best_effort("succeeded")
        return result
    except (DispatchDenied, ApprovalDenied):
        record_best_effort("denied")
        raise DispatchDenied("dispatch denied") from None
    except asyncio.CancelledError as cancellation:
        # An audit sink failure must not replace the caller's cancellation.
        # Keep the original cancellation observable and attach only a safe note.
        try:
            record("cancelled")
        except Exception:
            cancellation.add_note("Cancellation audit sink failed; inspect audit storage health.")
        raise
    except Exception:
        record_best_effort("failed")
        raise
