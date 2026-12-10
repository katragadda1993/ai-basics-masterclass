""""Loopback-only MCP configuration API.

This router edits declarative configuration only; it never launches a process,
connects to a remote endpoint, or grants a tool permission.
"""
from __future__ import annotations

import ipaddress
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from agent_platform.mcp.registry import MCPRegistry, MCPServerConfig

router = APIRouter(prefix="/v1/mcp/servers", tags=["mcp"])
registry = MCPRegistry(Path("data/mcp-servers.json"))


def _require_loopback(request: Request) -> None:
    peer = request.client.host if request.client else ""
    try:
        if not ipaddress.ip_address(peer).is_loopback:
            raise HTTPException(status_code=403, detail="MCP configuration is restricted to loopback clients.")
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Unable to verify a loopback client.") from exc

    origin = request.headers.get("origin")
    if origin:
        try:
            parsed = urlsplit(origin)
            origin_host = parsed.hostname or ""
            host_header = request.headers.get("host", "")
            if (
                parsed.scheme != "http"
                or not origin_host
                or not ipaddress.ip_address(origin_host).is_loopback
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in ("", "/")
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("origin must be a plain loopback HTTP origin")
            # Origin includes the port, which is part of the browser origin.
            # Comparing only hostnames incorrectly trusts another local port.
            if parsed.netloc.casefold() != host_header.casefold():
                raise ValueError("origin authority and Host must match exactly")
        except ValueError as exc:
            raise HTTPException(status_code=403, detail="Cross-origin MCP configuration requests are not allowed.") from exc


@router.get("")
def list_servers(request: Request) -> dict[str, list[dict[str, object]]]:
    _require_loopback(request)
    return {"servers": [item.model_dump(mode="json") for item in registry.list()]}


@router.put("/{name}")
def upsert_server(name: str, payload: MCPServerConfig, request: Request) -> dict[str, object]:
    _require_loopback(request)
    if name.casefold() != payload.name.casefold():
        raise HTTPException(status_code=400, detail="Path and configuration server names must match.")
    try:
        payload.validate_transport()
        registry.upsert(payload)
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "server": payload.model_dump(mode="json"),
        "connected": False,
        "permissions_changed": False,
        "message": "Configuration saved. Server lifecycle and tool grants are separate operations.",
    }


@router.delete("/{name}")
def remove_server(name: str, request: Request) -> dict[str, bool]:
    _require_loopback(request)
    registry.remove(name)
    return {"removed": True}
