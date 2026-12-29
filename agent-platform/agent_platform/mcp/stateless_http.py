"""MCP 2026-07-28 stateless Streamable HTTP JSON/SSE transport.

This deliberately implements the stateless request envelope separately from the
SDK-v1 session adapter. It supports tools/list pagination and tools/call. It
never falls back to legacy initialize semantics.
"""
from __future__ import annotations

import asyncio
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Mapping
from urllib.parse import urlsplit

import httpx

from agent_platform.mcp.header_params import extract_parameter_headers, header_annotations

PROTOCOL_VERSION = "2026-07-28"
# Only advertise versions for which this adapter implements the complete wire format.
SUPPORTED_PROTOCOL_VERSIONS = (PROTOCOL_VERSION,)


def _bounded_json_loads(payload: str | bytes, *, max_depth: int = 64) -> Any:
    """Decode untrusted MCP JSON only after bounding structural nesting.

    The byte limit bounds total work; this lexical pass bounds nesting before
    the standard decoder allocates nested Python containers. Braces inside JSON
    strings and escaped quotes do not affect the depth counter.
    """
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or not 1 <= max_depth <= 256:
        raise ValueError("JSON maximum depth must be an integer in [1, 256]")
    if not isinstance(payload, (str, bytes)):
        raise ValueError("MCP JSON payload must be text or bytes")
    try:
        source = payload.decode("utf-8", errors="strict") if isinstance(payload, bytes) else payload
    except UnicodeDecodeError as exc:
        raise ValueError("MCP JSON payload is not valid UTF-8") from exc
    depth = 0
    in_string = False
    escaped = False
    for char in source:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > max_depth:
                raise ValueError("MCP JSON response exceeded the nesting-depth limit")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                break
    try:
        return json.loads(source)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("malformed or excessively nested MCP JSON response") from exc


def _encode_header_value(value: str) -> str:
    """Encode MCP header values using the 2026-07-28 Base64 sentinel rule."""
    import base64

    if not isinstance(value, str):
        raise ValueError("MCP header value must be a string")
    safe_ascii = value == value.strip() and all(
        char == "\t" or 0x20 <= ord(char) <= 0x7E for char in value
    )
    sentinel = value.startswith("=?base64?") and value.endswith("?=")
    if safe_ascii and not sentinel:
        return value
    encoded = base64.b64encode(value.encode("utf-8")).decode("ascii")
    return f"=?base64?{encoded}?="


@dataclass(frozen=True, slots=True)
class StatelessHTTPConfig:
    server_id: str
    endpoint: str
    allowed_hosts: frozenset[str]
    headers: Mapping[str, str] = field(default_factory=dict, repr=False)
    timeout_seconds: float = 15.0
    max_response_bytes: int = 1_048_576
    max_json_depth: int = 64
    client_name: str = "local-agent-platform"
    client_version: str = "0.1.0"
    # A trusted egress proxy must resolve and enforce destination IP policy at connect time.
    # DNS-name endpoints are rejected without this boundary to prevent rebinding.
    egress_proxy: str | None = None


def validate_endpoint(config: StatelessHTTPConfig) -> str:
    if not config.server_id or len(config.server_id) > 128:
        raise ValueError("invalid server ID")
    if not 0 < config.timeout_seconds <= 300:
        raise ValueError("timeout must be in (0, 300]")
    if (
        isinstance(config.max_response_bytes, bool)
        or not isinstance(config.max_response_bytes, int)
        or not 1 <= config.max_response_bytes <= 16_777_216
    ):
        raise ValueError("max_response_bytes must be an integer in [1, 16777216]")
    if (
        isinstance(config.max_json_depth, bool)
        or not isinstance(config.max_json_depth, int)
        or not 1 <= config.max_json_depth <= 256
    ):
        raise ValueError("max_json_depth must be an integer in [1, 256]")
    parsed = urlsplit(config.endpoint)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("endpoint must be an absolute HTTP(S) URL")
    if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
        raise ValueError("endpoint user-info, query and fragment are forbidden")
    host = parsed.hostname.rstrip(".").lower()
    allowed = {item.rstrip(".").lower() for item in config.allowed_hosts}
    if host not in allowed:
        raise ValueError("endpoint host is not explicitly allowlisted")
    import ipaddress
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        effective = (
            address.ipv4_mapped
            if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None
            else address
        )
        if (
            effective.is_link_local or effective.is_multicast
            or effective.is_unspecified or effective.is_reserved
            or (effective.is_loopback and parsed.scheme != "http")
        ):
            raise ValueError("endpoint resolves to a prohibited special-use IP literal")
    if parsed.scheme == "http":
        if address is None or not address.is_loopback:
            raise ValueError("cleartext HTTP is allowed only for literal loopback IPs")
    if address is None and not config.egress_proxy:
        raise ValueError(
            "DNS-name MCP endpoints require a trusted egress proxy that pins and "
            "filters resolved destination IPs at connection time"
        )
    if config.egress_proxy is not None:
        proxy = urlsplit(config.egress_proxy)
        if (
            proxy.scheme not in {"http", "https"} or not proxy.hostname
            or proxy.username is not None or proxy.password is not None
            or proxy.query or proxy.fragment
        ):
            raise ValueError("egress_proxy must be an absolute HTTP(S) URL without credentials")
        if proxy.scheme == "http":
            try:
                proxy_ip = ipaddress.ip_address(proxy.hostname)
            except ValueError as exc:
                raise ValueError("cleartext egress proxy must use a literal loopback IP") from exc
            if not proxy_ip.is_loopback:
                raise ValueError("cleartext egress proxy must use a literal loopback IP")
    # Transport-owned headers must have one authoritative value. Allowing a
    # configured Host/Content-Length/MCP header to coexist with the values
    # generated below can create request-smuggling or routing ambiguity.
    reserved_headers = {
        "host", "content-length", "transfer-encoding", "connection",
        "proxy-connection", "keep-alive", "te", "trailer", "upgrade",
        "expect", "accept", "content-type",
    }
    seen_headers: set[str] = set()
    for key, value in config.headers.items():
        if (
            not isinstance(key, str)
            or not isinstance(value, str)
            or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", key)
            or any(char in value for char in "\r\n")
        ):
            raise ValueError("invalid HTTP header")
        normalized = key.casefold()
        if normalized in seen_headers:
            raise ValueError("duplicate HTTP header names are forbidden")
        seen_headers.add(normalized)
        if normalized in reserved_headers or normalized.startswith("mcp-"):
            raise ValueError("configured HTTP header is reserved for the MCP transport")
    return config.endpoint


class StatelessMCPHTTPConnection:
    """Stateless JSON-RPC client; each call is an independent HTTP POST."""

    def __init__(self, config: StatelessHTTPConfig, *, transport: httpx.AsyncBaseTransport | None = None):
        self.config = config
        self.endpoint = validate_endpoint(config)
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._next_id = 0
        self.protocol_version = PROTOCOL_VERSION

    async def __aenter__(self) -> "StatelessMCPHTTPConnection":
        self._client = httpx.AsyncClient(
            transport=self._transport,
            timeout=httpx.Timeout(self.config.timeout_seconds),
            follow_redirects=False,
            trust_env=False,
            proxy=self.config.egress_proxy,
        )
        return self

    async def __aexit__(self, *exc: Any) -> None:
        client, self._client = self._client, None
        if client is not None:
            await client.aclose()

    async def request(self, method: str, params: dict[str, Any] | None = None, *, name: str | None = None, extra_headers: Mapping[str, str] | None = None, progress_handler: Callable[[dict[str, Any]], Awaitable[None]] | None = None) -> dict[str, Any]:
        if self._client is None:
            raise RuntimeError("MCP stateless HTTP connection is not open")
        if not method or len(method) > 128:
            raise ValueError("invalid MCP method")
        self._next_id += 1
        request_id = self._next_id
        progress_token = f"{self.config.server_id}:{request_id}"
        meta = {
            "io.modelcontextprotocol/protocolVersion": self.protocol_version,
            "io.modelcontextprotocol/clientInfo": {
                "name": self.config.client_name, "version": self.config.client_version
            },
            "io.modelcontextprotocol/clientCapabilities": {},
            "progressToken": progress_token,
        }
        body: dict[str, Any] = {
            "jsonrpc": "2.0", "id": request_id, "method": method,
            "params": {**dict(params or {}), "_meta": meta},
        }
        headers = {
            **dict(self.config.headers),
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": self.protocol_version,
            "Mcp-Method": method,
        }
        header_name = name
        if header_name is None and method == "tools/call":
            header_name = body["params"].get("name")
        if header_name is None and method == "resources/read":
            header_name = body["params"].get("uri")
        if header_name is None and method == "prompts/get":
            header_name = body["params"].get("name")
        if header_name is not None:
            if not isinstance(header_name, str) or not header_name:
                raise ValueError("Mcp-Name must be a non-empty string")
            headers["Mcp-Name"] = _encode_header_value(header_name)
        # Only schema-derived MCP parameter headers may be added. Validate both
        # field-name and field-value because request() is also a public seam.
        existing = {key.casefold() for key in headers}
        for key, value in (extra_headers or {}).items():
            if (
                not isinstance(key, str)
                or not re.fullmatch(r"(?i)mcp-param-[!#$%&'*+.^_`|~0-9a-z-]+", key)
                or not isinstance(value, str)
                or any(not (char == "\\t" or 0x20 <= ord(char) <= 0x7E) for char in value)
                or key.casefold() in existing
            ):
                raise ValueError("invalid or duplicate MCP parameter header")
            existing.add(key.casefold())
            headers[key] = value
        try:
            async with asyncio.timeout(self.config.timeout_seconds):
                async with self._client.stream(
                    "POST", self.endpoint, json=body, headers=headers
                ) as response:
                    if response.status_code >= 400:
                        raise RuntimeError(
                            f"MCP HTTP request failed with status {response.status_code}"
                        )
                    content_type = (
                        response.headers.get("content-type", "")
                        .split(";", 1)[0].strip().lower()
                    )
                    if content_type == "application/json":
                        declared_length = response.headers.get("content-length")
                        if declared_length is not None:
                            try:
                                if int(declared_length) > self.config.max_response_bytes:
                                    raise ValueError("MCP JSON response exceeded the size limit")
                            except ValueError as exc:
                                if "size limit" in str(exc):
                                    raise
                                # Invalid Content-Length is not trusted; enforce the
                                # limit while consuming the response stream instead.
                        chunks: list[bytes] = []
                        received = 0
                        async for chunk in response.aiter_bytes():
                            received += len(chunk)
                            if received > self.config.max_response_bytes:
                                raise ValueError("MCP JSON response exceeded the size limit")
                            chunks.append(chunk)
                        try:
                            message = _bounded_json_loads(b"".join(chunks), max_depth=self.config.max_json_depth)
                        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                            raise ValueError("malformed MCP JSON response body") from exc
                    elif content_type == "text/event-stream":
                        message = await self._read_sse_final_response(
                            response, request_id=request_id,
                            progress_token=progress_token,
                            max_stream_bytes=self.config.max_response_bytes,
                            max_json_depth=self.config.max_json_depth,
                            progress_handler=progress_handler
                        )
                    else:
                        raise ValueError("unsupported MCP response content type")
        except TimeoutError as exc:
            raise TimeoutError(
                f"MCP request timed out after {self.config.timeout_seconds:g} seconds"
            ) from exc
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise ValueError("malformed MCP JSON-RPC response")
        if message.get("id") != request_id:
            raise ValueError("MCP response ID does not match request")
        if "error" in message:
            raise RuntimeError("MCP server returned a JSON-RPC error")
        result = message.get("result")
        if not isinstance(result, dict):
            raise ValueError("MCP response result must be an object")
        # Every result in protocol 2026-07-28 is explicitly complete or an
        # interim multi-round-trip request. This adapter does not implement
        # MRTR, so never let an input_required envelope masquerade as a
        # completed tool/list/discovery result.
        result_type = result.get("resultType")
        if result_type == "input_required":
            raise NotImplementedError(
                "MCP multi-round-trip input is not supported by this transport"
            )
        if result_type != "complete":
            raise ValueError("MCP result is missing or has an unsupported resultType")
        return result

    @staticmethod
    async def _read_sse_final_response(
        response: httpx.Response, *, request_id: int, progress_token: str,
        max_event_bytes: int = 1_048_576,
        max_stream_bytes: int = 1_048_576,
        max_json_depth: int = 64,
        progress_handler: Callable[[dict[str, Any]], Awaitable[None]] | None = None
    ) -> dict[str, Any]:
        """Consume a request-scoped SSE stream incrementally.

        Progress/log notifications are discarded here rather than buffered.
        The caller's asyncio deadline covers the complete stream lifetime.
        """
        data: list[str] = []
        event_bytes = 0
        last_progress = float("-inf")

        async def finish_event() -> dict[str, Any] | None:
            nonlocal data, event_bytes, last_progress
            if not data:
                event_bytes = 0
                return None
            raw = "\n".join(data)
            data = []
            event_bytes = 0
            decoded = _bounded_json_loads(raw, max_depth=max_json_depth)
            if not isinstance(decoded, dict) or decoded.get("jsonrpc") != "2.0":
                raise ValueError("malformed MCP SSE JSON-RPC message")
            # Request-scoped progress is delivered immediately; never buffer it
            # with the final response or expose arbitrary server notifications.
            if "id" not in decoded:
                if decoded.get("method") == "notifications/progress":
                    params = decoded.get("params")
                    if isinstance(params, dict) and params.get("progressToken") == progress_token:
                        progress = params.get("progress")
                        total = params.get("total")
                        if (
                            isinstance(progress, bool)
                            or not isinstance(progress, (int, float))
                            or not math.isfinite(progress)
                        ):
                            raise ValueError("MCP progress value must be a finite number")
                        if progress <= last_progress:
                            raise ValueError("MCP progress must increase monotonically")
                        if total is not None and (
                            isinstance(total, bool)
                            or not isinstance(total, (int, float))
                            or not math.isfinite(total)
                            or total <= 0
                            or progress > total
                        ):
                            raise ValueError("MCP progress total is invalid")
                        last_progress = float(progress)
                        # Validate correlation and ordering even when the caller
                        # does not subscribe to progress. Never forward the token.
                        if progress_handler is not None:
                            await progress_handler({
                                key: value for key, value in params.items()
                                if key != "progressToken"
                            })
                return None
            if decoded.get("id") != request_id:
                raise ValueError("MCP SSE response ID does not match request")
            return decoded

        # Parse raw bounded chunks rather than aiter_lines(): HTTPX's line
        # decoder may buffer an arbitrarily long line before yielding it.
        pending = bytearray()
        stream_bytes = 0

        async def process_line(raw_line: bytes) -> dict[str, Any] | None:
            nonlocal event_bytes
            if raw_line.endswith(b"\\r"):
                raw_line = raw_line[:-1]
            if len(raw_line) > max_event_bytes:
                raise ValueError("MCP SSE line exceeded the size limit")
            try:
                line = raw_line.decode("utf-8", errors="strict")
            except UnicodeDecodeError as exc:
                raise ValueError("MCP SSE line is not valid UTF-8") from exc
            if line == "":
                return await finish_event()
            if line.startswith(":") or line.startswith(("event:", "id:", "retry:")):
                return None
            if line.startswith("data:"):
                value = line[5:]
                if value.startswith(" "):
                    value = value[1:]
                event_bytes += len(value.encode("utf-8"))
                if event_bytes > max_event_bytes:
                    raise ValueError("MCP SSE event exceeded the size limit")
                data.append(value)
            return None

        async for chunk in response.aiter_bytes():
            stream_bytes += len(chunk)
            if stream_bytes > max_stream_bytes:
                raise ValueError("MCP SSE stream exceeded the size limit")
            pending.extend(chunk)
            while True:
                newline = pending.find(b"\\n")
                if newline < 0:
                    if len(pending) > max_event_bytes:
                        raise ValueError("MCP SSE line exceeded the size limit")
                    break
                raw_line = bytes(pending[:newline])
                del pending[:newline + 1]
                message = await process_line(raw_line)
                if message is not None:
                    return message

        if pending:
            message = await process_line(bytes(pending))
            if message is not None:
                return message
        message = await finish_event()
        if message is None:
            raise ValueError("MCP SSE response contained no final JSON-RPC response")

    @staticmethod
    def _final_sse_message(payload: str) -> dict[str, Any]:
        data: list[str] = []
        messages: list[dict[str, Any]] = []
        for line in payload.splitlines() + [""]:
            if line == "":
                if data:
                    decoded = _bounded_json_loads("\n".join(data))
                    if isinstance(decoded, dict) and "id" in decoded:
                        messages.append(decoded)
                    data = []
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())
        if not messages:
            raise ValueError("MCP SSE response contained no final JSON-RPC response")
        return messages[-1]

    async def discover(self) -> dict[str, Any]:
        """Discover a stateless server's protocol versions and capabilities.

        Discovery is explicit and validated before a caller chooses which
        protocol adapter to use. It does not silently downgrade or initialize
        a stateful session.
        """
        result = await self.request("server/discover")
        result_type = result.get("resultType")
        # This adapter does not implement multi-round-trip input requests.
        # A missing/unknown result type is not silently treated as complete.
        if result_type != "complete":
            raise ValueError("unsupported or missing server/discover resultType")
        versions = result.get("supportedVersions")
        capabilities = result.get("capabilities")
        metadata = result.get("_meta")
        server_info = (
            metadata.get("io.modelcontextprotocol/serverInfo")
            if isinstance(metadata, dict) else None
        )
        ttl_ms = result.get("ttlMs")
        cache_scope = result.get("cacheScope")
        if (
            not isinstance(versions, list)
            or not versions
            or any(not isinstance(item, str) or not item for item in versions)
            or len(set(versions)) != len(versions)
        ):
            raise ValueError("malformed server/discover supportedVersions")
        if not isinstance(capabilities, dict):
            raise ValueError("malformed server/discover capabilities")
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("malformed server/discover metadata")
        if server_info is not None and not isinstance(server_info, dict):
            raise ValueError("malformed server/discover serverInfo")
        if (
            isinstance(ttl_ms, bool)
            or not isinstance(ttl_ms, int)
            or ttl_ms < 0
            or cache_scope not in {"public", "private"}
        ):
            raise ValueError("malformed server/discover cache metadata")
        return result

    async def negotiate_protocol(self) -> str:
        """Select a protocol version implemented by this adapter.

        Discovery itself uses the current stateless wire version. A server that
        advertises only initialization-era versions is not compatible with this
        adapter; the caller must route it to the separate SDK-v1 transport.
        """
        discovery = await self.discover()
        advertised = discovery["supportedVersions"]
        selected = next(
            (version for version in SUPPORTED_PROTOCOL_VERSIONS if version in advertised),
            None,
        )
        if selected is None:
            raise RuntimeError(
                "MCP server has no protocol version supported by the stateless HTTP adapter"
            )
        self.protocol_version = selected
        return selected

    async def list_tools(
        self, *, page_size: int = 100, max_tools: int = 256,
        max_pages: int = 100, max_catalog_bytes: int = 2_097_152,
        max_tool_bytes: int = 131_072,
    ) -> list[dict[str, Any]]:
        """Fetch a catalog with independent page, count and byte budgets.

        MCP pagination exposes an opaque cursor, not a page-size parameter.
        Enforce the requested local page bound against each server response.
        """
        limits = (
            ("page_size", page_size, 1, 256),
            ("max_tools", max_tools, 1, 10_000),
            ("max_pages", max_pages, 1, 1_000),
            ("max_catalog_bytes", max_catalog_bytes, 1, 16_777_216),
            ("max_tool_bytes", max_tool_bytes, 1, 1_048_576),
        )
        for label, value, lower, upper in limits:
            if isinstance(value, bool) or not isinstance(value, int) or not lower <= value <= upper:
                raise ValueError(f"{label} must be an integer in [{lower}, {upper}]")
        cursor: str | None = None
        tools: list[dict[str, Any]] = []
        seen_cursors: set[str] = set()
        total_bytes = 0
        pages = 0
        while True:
            pages += 1
            if pages > max_pages:
                raise ValueError("MCP pagination exceeded the configured page limit")
            params: dict[str, Any] = {}
            if cursor is not None:
                params["cursor"] = cursor
            result = await self.request("tools/list", params)
            ttl_ms = result.get("ttlMs")
            cache_scope = result.get("cacheScope")
            if (
                isinstance(ttl_ms, bool)
                or not isinstance(ttl_ms, int)
                or ttl_ms < 0
                or cache_scope not in {"public", "private"}
            ):
                raise ValueError("malformed tools/list cache metadata")
            batch = result.get("tools")
            if not isinstance(batch, list) or any(not isinstance(item, dict) for item in batch):
                raise ValueError("malformed tools/list result")
            if len(batch) > page_size:
                raise ValueError("MCP tools/list page exceeded the configured page-size limit")
            for tool in batch:
                schema = tool.get("inputSchema", {})
                if not isinstance(schema, dict):
                    continue
                try:
                    header_annotations(schema)
                except ValueError:
                    # Per MCP, an invalid x-mcp-header annotation invalidates
                    # this tool definition, not the entire tools/list response.
                    continue
                try:
                    encoded = json.dumps(
                        tool, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=False, allow_nan=False,
                    ).encode("utf-8")
                except (TypeError, ValueError) as exc:
                    raise ValueError("MCP tool definition is not valid JSON data") from exc
                if len(encoded) > max_tool_bytes:
                    raise ValueError("MCP tool exceeded the per-tool size limit")
                if len(tools) >= max_tools:
                    raise ValueError("MCP tool catalog exceeded the tool-count limit")
                total_bytes += len(encoded)
                if total_bytes > max_catalog_bytes:
                    raise ValueError("MCP tool catalog exceeded the aggregate size limit")
                tools.append(tool)
            next_cursor = result.get("nextCursor")
            if next_cursor is None:
                return tools
            if (
                not isinstance(next_cursor, str) or not next_cursor
                or len(next_cursor.encode("utf-8")) > 4096
                or next_cursor in seen_cursors
            ):
                raise ValueError("invalid or repeated MCP pagination cursor")
            seen_cursors.add(next_cursor)
            cursor = next_cursor

    async def call_tool_with_schema(
        self, name: str, arguments: dict[str, Any],
        *, input_schema: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Invoke with the exact schema returned by registry discovery."""
        return await self.call_tool(name, arguments, input_schema=input_schema)

    async def call_tool(
        self, name: str, arguments: dict[str, Any],
        *, input_schema: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(arguments, dict):
            raise ValueError("MCP tool arguments must be an object")
        parameter_headers = (
            extract_parameter_headers(input_schema, arguments) if input_schema is not None else {}
        )
        return await self.request(
            "tools/call", {"name": name, "arguments": arguments},
            name=name, extra_headers=parameter_headers,
        )
