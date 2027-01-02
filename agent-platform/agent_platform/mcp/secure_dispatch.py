"""Unified permission and approval gate for native and MCP tool dispatch."""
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
    policy_hash: str | None = None,
    policy_is_current: Callable[[], bool] | None = None,
    audit: AuditSink | None = None,
) -> Any:
    """Authorize a call; writes require an approval bound to the current policy.

    The policy fingerprint is supplied by the trusted policy/catalog layer, not
    by model output. A missing or changed fingerprint fails closed before invoke.
    """
    if not all(isinstance(value, str) and value.strip() for value in
               (operator_id, server_id, tool_name)):
        raise DispatchDenied("dispatch denied")

    def record(outcome: str) -> None:
        if audit is not None:
            audit({"operator_id": operator_id, "server_id": server_id,
                   "tool_name": tool_name, "risk": risk.value, "outcome": outcome})

    def record_best_effort(outcome: str) -> None:
        try:
            record(outcome)
        except Exception:
            warnings.warn(
                f"Audit sink failed while recording dispatch outcome: {outcome}",
                RuntimeWarning, stacklevel=2,
            )

    def record_required(outcome: str) -> None:
        if audit is None:
            raise DispatchDenied("audit sink required before write dispatch")
        try:
            record(outcome)
        except Exception as exc:
            raise DispatchDenied("audit sink unavailable; write dispatch blocked") from exc

    try:
        if not has_grant(operator_id, server_id, tool_name, risk):
            raise DispatchDenied("dispatch denied")
        if risk is not ToolRisk.READ_ONLY:
            if not approval_ticket or not isinstance(policy_hash, str) or not policy_hash.strip():
                raise DispatchDenied("approval required")
            approvals.consume(
                approval_ticket, operator_id=operator_id, server_id=server_id,
                tool_name=tool_name, arguments=arguments, policy_hash=policy_hash,
            )
            # A write must have a successful authorization audit event before any
            # external side effect. The one-time ticket is already consumed:
            # if audit persistence fails, fail closed and never replay it.
            record_required("authorized")
        # Re-check the catalog generation after consuming approval and directly
        # before invocation. This rejects refreshes that land during validation
        # or approval handling; remote calls are never replayed on a mismatch.
        if policy_is_current is not None and not policy_is_current():
            raise DispatchDenied("dispatch denied")
        result = invoke(arguments)
        if inspect.isawaitable(result):
            result = await result
        record_best_effort("succeeded")
        return result
    except (DispatchDenied, ApprovalDenied):
        record_best_effort("denied")
        raise DispatchDenied("dispatch denied") from None
    except asyncio.CancelledError as cancellation:
        try:
            record("cancelled")
        except Exception:
            cancellation.add_note("Cancellation audit sink failed; inspect audit storage health.")
        raise
    except Exception:
        record_best_effort("failed")
        raise

async def dispatch_catalog_tool(
    *,
    approvals: AuthenticatedApprovalStore,
    catalog: Any,
    operator_id: str,
    server_id: str,
    tool_name: str,
    arguments: Any,
    approval_ticket: str | None,
    has_grant: GrantChecker,
    invoke: Callable[[Any], Any | Awaitable[Any]],
    audit: AuditSink | None = None,
) -> Any:
    """Validate and authorize using trusted, current catalog state.

    Callers cannot supply a risk label or policy fingerprint. Both are derived
    from the operator-managed catalog immediately before dispatch, and model
    arguments are validated against its current schema.
    """
    try:
        # Capture the policy fingerprint and tool definition under one
        # catalog lock. Separate find()/validate()/fingerprint() calls permit
        # a concurrent refresh to pair an old risk/schema with a new approval
        # fingerprint (a confused-deputy / TOCTOU authorization gap).
        snapshot = catalog.snapshot(server_id, tool_name)
        if snapshot is None:
            raise DispatchDenied("dispatch denied")
        current_policy_hash, tool = snapshot
        risk_by_label = {
            "read": ToolRisk.READ_ONLY,
            "write": ToolRisk.WRITE,
            "consequential": ToolRisk.CONSEQUENTIAL,
        }
        risk = risk_by_label.get(tool.get("_risk"))
        if risk is None:
            raise DispatchDenied("dispatch denied")
        validated_arguments = catalog.validate_tool_arguments(
            tool, tool_name, arguments
        )
    except (KeyError, TypeError, ValueError):
        raise DispatchDenied("dispatch denied") from None

    def policy_is_current() -> bool:
        latest = catalog.snapshot(server_id, tool_name)
        return latest is not None and latest[0] == current_policy_hash

    return await secure_dispatch(
        approvals=approvals,
        operator_id=operator_id,
        server_id=server_id,
        tool_name=tool_name,
        arguments=validated_arguments,
        risk=risk,
        approval_ticket=approval_ticket,
        has_grant=has_grant,
        invoke=invoke,
        policy_hash=current_policy_hash,
        policy_is_current=policy_is_current,
        audit=audit,
    )
