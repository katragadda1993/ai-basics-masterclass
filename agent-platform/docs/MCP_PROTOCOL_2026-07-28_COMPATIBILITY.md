# MCP 2026-07-28 Streamable HTTP compatibility checklist

**Reviewed:** 2026-12-15  
**Reference:** [Official Streamable HTTP specification](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx)  
**Scope:** Operator and maintainer verification checklist. This document does not assert that every item below is implemented or tested by the current adapter.

## Why this review is needed

The 2026-07-28 revision changes the Streamable HTTP wire contract from earlier 2025 revisions. In particular, the modern transport is stateless at the protocol core: each request is a POST to one MCP endpoint, request-scoped SSE is optional, and protocol-level sessions and the standalone GET stream are removed. A client that only understands the 2025-11-25 session model can appear to connect while mishandling newer servers.

## Required client behavior to verify

- Send each JSON-RPC request as its own HTTP POST to the configured MCP endpoint.
- Send `Accept: application/json, text/event-stream`.
- Send `MCP-Protocol-Version` matching the protocol version in request metadata.
- Send `Mcp-Method` for every request and `Mcp-Name` for `tools/call`, `resources/read`, and `prompts/get`.
- Accept either one JSON response or a request-scoped SSE stream; assemble notifications and the final JSON-RPC response without confusing them with independent server requests.
- Treat closing an SSE response as cancellation for that request; do not send the legacy stdio cancellation notification over this HTTP transport.
- Handle protocol-version negotiation errors distinctly from generic HTTP 400 responses. Do not downgrade on a recognized modern protocol error.
- Retain an explicitly tested compatibility path for older supported versions; do not infer compatibility from a generic HTTP error alone.
- Enforce bounded response sizes, deadlines and safe JSON parsing for both JSON and SSE paths.

## Security checks

- Validate endpoint scheme and host before connecting. HTTPS is required for remote endpoints; plain HTTP is restricted to loopback.
- Prevent SSRF and DNS rebinding with an egress policy or proxy that validates resolved addresses at connection time. A hostname allowlist alone does not pin DNS resolution.
- Do not forward user-supplied arbitrary headers. Authentication headers must come from a secret reference and be redacted from traces.
- Treat tool metadata, progress messages, resource contents and tool results as untrusted input. They cannot grant permissions or change local policy.
- Never expose raw OAuth tokens, environment values or bearer approval tickets to model context, UI summaries or logs.

## Three implementation strategies considered

1. **Keep only the older session-oriented transport.** Lowest immediate code change, but risks incompatibility with the current stateless revision.
2. **Write a bespoke JSON-RPC/HTTP/SSE stack.** Gives precise control, but creates a large protocol-maintenance and parsing surface.
3. **Use the official MCP SDK, pin a tested SDK range, and maintain wire-level contract fixtures for both modern and explicitly supported legacy peers.** Selected direction because it minimizes custom protocol code while preserving regression coverage at the boundary.

The SDK choice does not remove the need for contract tests: a dependency upgrade can change negotiation, SSE assembly, cancellation and error mapping.

## Failure-injection matrix

| Scenario | Required outcome |
|---|---|
| Server returns a supported-version negotiation error | Retry only with an advertised supported version |
| Server returns an unrecognized HTTP 400 | Do not blindly retry a legacy handshake; classify and record safely |
| JSON response is malformed or oversized | Reject; preserve the prior valid catalog |
| SSE emits progress then a valid final response | Return final result; progress is metadata only |
| SSE disconnects before final response | Mark outcome indeterminate; do not replay a write |
| Caller cancels | Close response stream and propagate cancellation |
| DNS answer changes to a private or link-local address | Block at egress boundary |
| Tool catalog changes after approval review | Invalidate review and require a fresh decision |

## Verification commands

Run from `agent-platform/` after installing the locked development dependencies:

```bash
pytest -q tests/test_mcp_sdk_client.py tests/test_mcp_sdk_listing_limits.py tests/test_mcp_manager.py
ruff check src tests
ruff format --check src tests
mypy src
```

These commands are a proposed focused gate for this compatibility review. They have **not** been executed by the automation run that added this document.

## Current evidence boundary

The project README states that its MCP adapter uses the official Python SDK 2.x and supports stdio plus Streamable HTTP, with compatibility handling for 2026-07-28 and legacy 2025-11-25 peers. That statement is a project implementation claim, not proof of conformance to every wire-level requirement listed above. The acceptance tests must include modern stateless POST peers, legacy peers, JSON and SSE responses, protocol-version errors, cancellation and DNS/egress failure injection before broader conformance is claimed.

No GitHub MCP credentials or live GitHub MCP server are configured by this review.
