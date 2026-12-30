"""Composable FastAPI application factory for the local approval surface.

Authentication is deliberately delegated to the embedding host. This module
never exposes a login/session-issuance HTTP endpoint.
"""
from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Response

from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.audit_outbox import SQLiteAuditOutbox
from agent_platform.mcp.audit_relay import AuditConsumer, AuditOutboxRelay
from agent_platform.mcp.audit_sink import SQLiteAuditSink
from agent_platform.mcp.config_store import SQLiteMCPConfigStore
from agent_platform.mcp.connection_protocol import MCPConnectionFactoryProtocol
from agent_platform.mcp.registry import MCPServerRegistry
from agent_platform.web.approval_inbox import create_approval_inbox_router
from agent_platform.web.approvals import create_approval_router
from agent_platform.web.sessions import (
    SQLiteSessionStore,
    approval_session_dependency,
    set_session_cookie,
)


def create_app(
    database_path: str | Path,
    *,
    csrf_secret: bytes,
    cookie_secure: bool = True,
    session_ttl_seconds: int = 28_800,
    catalog_deployment_epoch: str | None = None,
    mcp_connection_factory: MCPConnectionFactoryProtocol | None = None,
    mcp_allowed_commands: frozenset[str] | None = None,
    mcp_workspace_root: str | Path | None = None,
    mcp_connection_timeout_seconds: float = 15,
    mcp_audit_consumer: AuditConsumer | None = None,
) -> FastAPI:
    """Create the approval UI/API with durable SQLite stores.

    The caller must authenticate operators before calling
    :func:`issue_operator_session`. Use a random deployment-managed CSRF
    secret (at least 32 bytes); do not derive it from a model/API credential.
    For multi-worker deployments, set AGENT_PLATFORM_CATALOG_DEPLOYMENT_EPOCH
    to the same non-secret release identifier on every worker and change it
    for each deployment. Without it, the catalog uses a process-unique epoch,
    which is safe for single-worker operation but invalidates other workers.
    """
    if not isinstance(csrf_secret, bytes) or len(csrf_secret) < 32:
        raise ValueError("csrf_secret must contain at least 32 random bytes")
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    sessions = SQLiteSessionStore(str(path), ttl_seconds=session_ttl_seconds)
    approvals = SQLiteApprovalStore(str(path))
    # Catalog generations and approval tickets share one durable database.
    # Supply the same catalog_deployment_epoch to every worker in a deployment;
    # changing it on a new deployment invalidates tickets from the old one.
    from agent_platform.mcp.catalog import CatalogCache

    if catalog_deployment_epoch is None:
        catalog_deployment_epoch = os.getenv("AGENT_PLATFORM_CATALOG_DEPLOYMENT_EPOCH")
    catalog = CatalogCache(
        state_path=str(path), deployment_epoch=catalog_deployment_epoch,
    )
    # The app owns registry lifecycle and shares the durable catalog used by
    # approval fingerprints. The embedding operator supplies transport policy.
    def unavailable_connection_factory(_config: Any) -> Any:
        raise RuntimeError(
            "no MCP connection factory configured; inject a policy-enforcing factory"
        )

    if (mcp_allowed_commands is None) != (mcp_workspace_root is None):
        raise ValueError(
            "mcp_allowed_commands and mcp_workspace_root must be configured together"
        )
    if mcp_connection_factory is not None:
        connection_factory = mcp_connection_factory
    elif mcp_allowed_commands is not None and mcp_workspace_root is not None:
        from agent_platform.mcp.stdio_factory import AllowlistedStdioConnectionFactory

        connection_factory = AllowlistedStdioConnectionFactory(
            allowed_commands=mcp_allowed_commands,
            workspace_root=mcp_workspace_root,
            timeout_seconds=mcp_connection_timeout_seconds,
        )
    else:
        connection_factory = unavailable_connection_factory

    registry = MCPServerRegistry(catalog, connection_factory=connection_factory)
    mcp_config_store = SQLiteMCPConfigStore(path)
    audit_outbox = SQLiteAuditOutbox(str(path))
    audit_sink = SQLiteAuditSink(audit_outbox)
    audit_relay = (
        AuditOutboxRelay(audit_outbox, mcp_audit_consumer)
        if mcp_audit_consumer is not None else None
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        relay_task = (
            asyncio.create_task(audit_relay.run_forever(), name="mcp-audit-relay")
            if audit_relay is not None else None
        )
        try:
            yield
        finally:
            if relay_task is not None:
                relay_task.cancel()
                try:
                    await relay_task
                except asyncio.CancelledError:
                    pass
            await registry.close()

    require_session = approval_session_dependency(sessions)

    app = FastAPI(title="Local Agent Platform", version="0.1.0", lifespan=lifespan)
    app.state.session_store = sessions
    app.state.approval_store = approvals
    app.state.mcp_catalog = catalog
    app.state.mcp_registry = registry
    app.state.mcp_config_store = mcp_config_store
    app.state.mcp_audit_outbox = audit_outbox
    app.state.mcp_audit_sink = audit_sink
    app.state.mcp_audit_relay = audit_relay
    app.state.catalog_deployment_epoch = catalog.deployment_epoch
    app.state.cookie_secure = cookie_secure

    @app.get("/healthz", tags=["operations"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(create_approval_router(
        approvals, session_dependency=require_session, csrf_secret=csrf_secret,
    ))
    app.include_router(create_approval_inbox_router(
        session_dependency=require_session,
    ))
    return app


def issue_operator_session(
    app: FastAPI,
    response: Response,
    operator_id: str,
) -> None:
    """Issue a browser session only after the host has authenticated the operator."""
    store: Any = getattr(app.state, "session_store", None)
    if not isinstance(store, SQLiteSessionStore):
        raise RuntimeError("application was not created by create_app")
    token = store.create(operator_id)
    set_session_cookie(
        response, token, secure=bool(app.state.cookie_secure),
    )
