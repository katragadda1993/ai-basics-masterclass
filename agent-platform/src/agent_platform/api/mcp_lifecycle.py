"""Operator-triggered MCP lifecycle API; no tool invocation is exposed here."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from agent_platform.api.mcp_routes import _require_loopback
from agent_platform.mcp.manager import MCPManager

router = APIRouter(prefix="/v1/mcp/lifecycle", tags=["mcp-lifecycle"])


def _manager(request: Request) -> MCPManager:
    manager = getattr(request.app.state, "mcp_manager", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="MCP lifecycle is unavailable.")
    return manager


@router.get("/status")
def status(request: Request) -> dict[str, object]:
    _require_loopback(request)
    return {
        "servers": [
            {
                "name": item.name,
                "state": item.state,
                "tools": item.tools,
                "resources": item.resources,
                "prompts": item.prompts,
                "error": item.error,
            }
            for item in _manager(request).status()
        ]
    }


@router.post("/servers/{name}/start")
async def start(name: str, request: Request) -> dict[str, object]:
    _require_loopback(request)
    try:
        result = await _manager(request).start(name)
    except (KeyError, PermissionError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=409, detail=type(exc).__name__) from exc
    return {"name": result.name, "state": result.state, "tools": result.tools}


@router.post("/servers/{name}/stop")
async def stop(name: str, request: Request) -> dict[str, object]:
    _require_loopback(request)
    try:
        result = await _manager(request).stop(name)
    except (KeyError, PermissionError, RuntimeError) as exc:
        raise HTTPException(status_code=409, detail=type(exc).__name__) from exc
    return {"name": result.name, "state": result.state}


@router.post("/reconcile")
async def reconcile(request: Request) -> dict[str, object]:
    _require_loopback(request)
    try:
        results = await _manager(request).reconcile()
    except (RuntimeError, ValueError, PermissionError) as exc:
        raise HTTPException(status_code=409, detail=type(exc).__name__) from exc
    return {
        "servers": [{"name": item.name, "state": item.state} for item in results]
    }
