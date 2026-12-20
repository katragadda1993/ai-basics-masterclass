"""Policy-checked Streamable HTTP MCP client for the maintained SDK v1 line.

Credentials are injected by the application secret resolver and excluded from
configuration reprs. The SDK is pinned to a release with same-origin redirect
handling; do not lower that pin without a redirect-leak regression test.
"""
from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
import ipaddress
from typing import Any, Mapping
from urllib.parse import urlsplit

from .connection_protocol import MCPConnectionProtocol


# The pinned Python SDK v1 client uses the stateful initialize/session protocol.
# Do not silently label it compatible with the stateless 2026-07-28 revision.
SDK_V1_PROTOCOL_VERSION = "2025-11-25"


@dataclass(frozen=True, slots=True)
class MCPHTTPServerConfig:
    server_id: str
    endpoint: str
    allowed_hosts: frozenset[str]
    protocol_version: str = SDK_V1_PROTOCOL_VERSION
    headers: Mapping[str, str] = field(default_factory=dict, repr=False)
    timeout_seconds: float = 15.0
    sse_read_timeout_seconds: float = 300.0


def validate_http_endpoint(config: MCPHTTPServerConfig) -> str:
    """Require an exact host grant and reject special-use IP destinations.

    RFC1918/ULA addresses remain usable for explicitly allowlisted enterprise
    services. Link-local, multicast, unspecified, reserved and HTTPS loopback
    literals are rejected even if accidentally added to the host allowlist.
    This SDK-v1 adapter has no enforced egress-proxy hook. DNS-name endpoints
    are therefore rejected rather than relying on an operator's host allowlist,
    which cannot prevent DNS rebinding. Use the separate stateless adapter with
    a trusted egress proxy for remote DNS names; literal private IPs remain
    available only when explicitly allowlisted and protected by network policy.
    """
    if not config.server_id or len(config.server_id) > 128:
        raise ValueError("invalid server ID")
    if config.protocol_version != SDK_V1_PROTOCOL_VERSION:
        raise ValueError(
            "unsupported MCP protocol version for SDK v1 transport; "
            f"supported version is {SDK_V1_PROTOCOL_VERSION}"
        )
    if not 0 < config.timeout_seconds <= 300:
        raise ValueError("timeout must be in (0, 300]")
    if not 0 < config.sse_read_timeout_seconds <= 900:
        raise ValueError("SSE read timeout must be in (0, 900]")
    parsed = urlsplit(config.endpoint)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("endpoint must be an absolute HTTP(S) URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("endpoint user-info is forbidden; use secret-backed headers")
    if parsed.query or parsed.fragment:
        raise ValueError("endpoint query and fragment are forbidden")
    host = parsed.hostname.rstrip(".").lower()
    allowed = {item.rstrip(".").lower() for item in config.allowed_hosts}
    if host not in allowed:
        raise ValueError("endpoint host is not explicitly allowlisted")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is None:
        raise ValueError(
            "SDK-v1 MCP HTTP adapter rejects DNS-name endpoints because it cannot "
            "enforce connection-time DNS pinning; use the stateless adapter with "
            "a trusted egress proxy"
        )
    if address is not None:
        effective_address = (
            address.ipv4_mapped
            if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None
            else address
        )
        if (
            effective_address.is_link_local
            or effective_address.is_multicast
            or effective_address.is_unspecified
            or effective_address.is_reserved
            or (effective_address.is_loopback and parsed.scheme != "http")
        ):
            raise ValueError("endpoint resolves to a prohibited special-use IP literal")
    if parsed.scheme == "http":
        if address is None or not address.is_loopback:
            raise ValueError("cleartext HTTP is allowed only for literal loopback IPs")
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError("invalid endpoint port")
    for key, value in config.headers.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ValueError("HTTP headers must be string pairs")
        if not key or any(c in key + value for c in "\r\n"):
            raise ValueError("invalid HTTP header")
    return config.endpoint


class MCPHTTPConnection(MCPConnectionProtocol):
    """One Streamable HTTP session; registry owns its lifecycle."""

    def __init__(self, config: MCPHTTPServerConfig) -> None:
        self.config = config
        self.endpoint = validate_http_endpoint(config)
        self._stack: AsyncExitStack | None = None
        self._session: Any = None

    async def __aenter__(self) -> "MCPHTTPConnection":
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client

        stack = AsyncExitStack()
        await stack.__aenter__()
        try:
            read_stream, write_stream, _ = await asyncio.wait_for(
                stack.enter_async_context(
                    streamablehttp_client(
                        url=self.endpoint,
                        headers=dict(self.config.headers),
                        timeout=self.config.timeout_seconds,
                        sse_read_timeout=self.config.sse_read_timeout_seconds,
                    )
                ),
                timeout=self.config.timeout_seconds,
            )
            session = await asyncio.wait_for(
                stack.enter_async_context(ClientSession(read_stream, write_stream)),
                timeout=self.config.timeout_seconds,
            )
            await asyncio.wait_for(session.initialize(), timeout=self.config.timeout_seconds)
        except BaseException:
            await stack.__aexit__(None, None, None)
            raise
        self._stack, self._session = stack, session
        return self

    async def __aexit__(self, *exc: Any) -> None:
        stack, self._stack = self._stack, None
        self._session = None
        if stack is not None:
            await stack.__aexit__(*exc)

    async def list_tools(self) -> list[Any]:
        if self._session is None:
            raise RuntimeError("MCP HTTP connection is not open")
        result = await asyncio.wait_for(
            self._session.list_tools(), timeout=self.config.timeout_seconds
        )
        return list(result.tools)

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        if self._session is None:
            raise RuntimeError("MCP HTTP connection is not open")
        return await asyncio.wait_for(
            self._session.call_tool(name, arguments), timeout=self.config.timeout_seconds
        )
