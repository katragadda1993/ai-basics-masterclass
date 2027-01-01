from __future__ import annotations

import pytest

from agent_platform.mcp.authenticated_approval import AuthenticatedApprovalStore
from agent_platform.mcp.secure_dispatch import DispatchDenied, secure_dispatch


@pytest.mark.asyncio
@pytest.mark.parametrize("risk", ["read_only", "write", "consequential", None, object()])
async def test_secure_dispatch_rejects_non_enum_risk_before_grant_or_invoke(tmp_path, risk):
    store = AuthenticatedApprovalStore(tmp_path / "approvals.sqlite")
    calls = []
    grant_checks = []

    with pytest.raises(DispatchDenied, match="dispatch denied"):
        await secure_dispatch(
            approvals=store,
            operator_id="alice",
            server_id="local",
            tool_name="inspect",
            arguments={},
            risk=risk,
            approval_ticket=None,
            has_grant=lambda *args: grant_checks.append(args) or True,
            invoke=lambda value: calls.append(value),
        )

    assert grant_checks == []
    assert calls == []
