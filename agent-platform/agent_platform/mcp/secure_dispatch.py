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

    invocation_started = False
    external_effect_possible = risk is not ToolRisk.READ_ONLY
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
            # Persist intent before crossing the external side-effect boundary.
            # If the process dies after this point, operators can distinguish an
            # uncertain invocation from a call that was never dispatched.
            record_required("dispatch_started")
        invocation_started = True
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
            record("outcome_unknown" if external_effect_possible and invocation_started
                   else "cancelled")
        except Exception:
            cancellation.add_note("Cancellation audit sink failed; inspect audit storage health.")
        raise
    except Exception:
        # Once a remote write has started, an exception cannot prove that the
        # remote side did not commit. Never label it as a definite failure.
        record_best_effort(
            "outcome_unknown" if external_effect_possible and invocation_started
            else "failed"
        )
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
        tool = catalog.find(server_id, tool_name)
        if tool is None:
            raise DispatchDenied("dispatch denied")
        risk_by_label = {
            "read": ToolRisk.READ_ONLY,
            "write": ToolRisk.WRITE,
            "consequential": ToolRisk.CONSEQUENTIAL,
        }
        risk = risk_by_label.get(tool.get("_risk"))
        if risk is None:
            raise DispatchDenied("dispatch denied")
        validated_arguments = catalog.validate_arguments(
            server_id, tool_name, arguments
        )
        current_policy_hash = catalog.fingerprint(server_id)
    except (KeyError, TypeError, ValueError):
        raise DispatchDenied("dispatch denied") from None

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
        audit=audit,
    )
