from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.invocation import MCPInvocationGate
from agent_platform.web.approvals import ApprovalSession, create_approval_router


class Connection:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def call_tool(self, name: str, arguments: dict[str, object]) -> dict[str, bool]:
        self.calls.append((name, arguments))
        return {"ok": True}


@pytest.mark.asyncio
async def test_authenticated_approval_api_authorizes_exact_gate_ticket(tmp_path):
    # The API and invocation gate must share the same durable ticket store.
    store = SQLiteApprovalStore(str(tmp_path / "shared-approvals.sqlite"))
    csrf_secret = b"integration-test-secret-with-at-least-32-bytes"
    app = FastAPI()

    def session_dependency() -> ApprovalSession:
        return ApprovalSession(session_id="browser-session", operator_id="alice")

    app.include_router(create_approval_router(
        store,
        session_dependency=session_dependency,
        csrf_secret=csrf_secret,
    ))
    client = TestClient(app)

    connection = Connection()
    catalog = CatalogCache()
    catalog.update(
        "github",
        [{
            "name": "create_pull_request",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "head": {"type": "string"},
                    "base": {"type": "string"},
                },
                "required": ["title", "head", "base"],
                "additionalProperties": False,
            },
        }],
        risk_overrides={"create_pull_request": "write"},
    )

    async def audit(_event: dict[str, str]) -> None:
        return None

    gate = MCPInvocationGate(
        catalog,
        store,
        lambda server_id: connection if server_id == "github" else None,
        lambda operator, server, tool, risk: (
            operator == "alice"
            and server == "github"
            and tool == "create_pull_request"
            and risk == "write"
        ),
        lambda credential: "alice" if credential == "alice-session" else None,
        audit,
    )

    arguments = {
        "title": "Add integration coverage",
        "head": "feature/test",
        "base": "main",
    }
    ticket = gate.prepare(
        "alice-session", "github", "create_pull_request", arguments
    )
    assert ticket is not None
    assert connection.calls == []

    # A different operator cannot discover or approve Alice's ticket, even
    # when the opaque ticket identifier is known.
    assert store.list_pending("mallory") == []
    assert store.approve(ticket, "mallory") is False
    alice_inbox = store.list_pending("alice")
    assert len(alice_inbox) == 1
    assert alice_inbox[0]["ticket"] == ticket
    assert alice_inbox[0]["state"] == "pending"
    assert store.list_events("mallory") == []

    csrf_response = client.get("/api/v1/approvals/csrf")
    assert csrf_response.status_code == 200
    csrf = csrf_response.json()["token"]

    inbox = client.get("/api/v1/approvals")
    assert inbox.status_code == 200
    assert [item["ticket"] for item in inbox.json()["items"]] == [ticket]
    assert "arguments" not in inbox.json()["items"][0]

    decision = client.post(
        "/api/v1/approvals/approve",
        json={"ticket": ticket},
        headers={"X-CSRF-Token": csrf},
    )
    assert decision.status_code == 200
    assert decision.json() == {"status": "approved"}

    result = await gate.invoke(
        "alice-session",
        "github",
        "create_pull_request",
        arguments,
        approval_ticket=ticket,
    )
    assert result == {"ok": True}
    assert connection.calls == [("create_pull_request", arguments)]

    # Approval is consumed once; replay cannot dispatch a duplicate write.
    with pytest.raises(PermissionError, match="valid, unexpired approval"):
        await gate.invoke(
            "alice-session",
            "github",
            "create_pull_request",
            arguments,
            approval_ticket=ticket,
        )
    assert len(connection.calls) == 1
