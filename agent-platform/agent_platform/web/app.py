"""Composable FastAPI application factory for the local approval surface.

Authentication is deliberately delegated to the embedding host. This module
never exposes a login/session-issuance HTTP endpoint.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Response

from agent_platform.mcp.approval_store import SQLiteApprovalStore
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
    require_session = approval_session_dependency(sessions)

    app = FastAPI(title="Local Agent Platform", version="0.1.0")
    app.state.session_store = sessions
    app.state.approval_store = approvals
    app.state.mcp_catalog = catalog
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
