# ADR-0007: MCP Python SDK v2 migration boundary

- Status: accepted; migration deferred pending executable compatibility tests
- Date: 2026-12-26
- Scope: `agent-platform/` only

## Context

The product currently pins `mcp==1.30.1` for its production legacy Streamable HTTP adapter. The separate stateless HTTP implementation is experimental and is not an SDK v2 adapter. The official Python SDK release page identifies v2.4.1 (2026-12-21) as the current v2 release. SDK v2 speaks the 2026-07-28 protocol revision while retaining compatibility with earlier protocol clients/servers; its `Client` probes `server/discover` and falls back to the legacy initialize handshake.

A dependency bump alone would be unsafe: the v2 line changes public APIs, connection semantics, OAuth interfaces, and protocol-era behavior. The existing redirect and endpoint policy is part of this product's security boundary.

## Alternatives considered

1. **Upgrade the existing adapter in place.** Lowest apparent maintenance cost, but couples a breaking SDK migration to the only production transport and makes regressions difficult to isolate.
2. **Keep v1 indefinitely.** Preserves current behavior but leaves the production client on a maintenance-only SDK line and blocks supported v2 capabilities.
3. **Add a separately selected v2 adapter behind the existing transport-neutral connection protocols.** Preserves the known-good v1 path, enables a controlled migration, and allows the same invocation/grant/approval/audit gate to remain transport-independent.

## Decision

Choose option 3. Keep the v1 dependency pin until a dedicated v2 adapter passes the acceptance matrix below. Do not silently route existing server configurations to v2. Do not treat the experimental raw HTTP adapter as proof of SDK v2 compatibility.

## Required acceptance matrix before enabling v2

- stdio client connect/list/call/close, including malformed server output
- Streamable HTTP with both 2026-07-28 discovery and legacy initialize fallback
- redirect policy: no cross-origin credential forwarding; HTTPS required for remote endpoints
- OAuth token storage through a secret reference or protected store; tokens never enter prompts, traces, or logs
- cancellation and timeout with writes marked outcome-unknown and never blindly replayed
- cursor pagination, progress, server disconnect/reconnect and capability/catalog invalidation
- schema validation and the exact same external grant, approval, and durable pre-dispatch audit gate as v1
- mock-server tests plus a live local smoke test; GitHub access remains opt-in and user-configured

## Compatibility snapshot

| Component | Current status |
|---|---|
| Official Python SDK v1.30.1 | Pinned production dependency for legacy SDK transport |
| Official Python SDK v2.4.1 | Current upstream release; migration target, not integrated |
| Raw 2026-07-28 stateless HTTP adapter | Experimental partial protocol implementation; not SDK v2 |
| Transport-neutral registry and invocation gate | Existing shared lifecycle/security boundary |
| v2 OAuth and remote-server lifecycle | Planned; not claimed implemented |

## Rollout and rollback

Implement v2 as an opt-in adapter with an explicit transport configuration discriminator. Run the complete acceptance matrix against mock servers before enabling it for a user-configured server. Keep v1 available during rollout. If any redirect, OAuth, cancellation, approval, audit, or schema test fails, disable the v2 adapter without changing the v1 pin.

## Evidence

Official upstream sources checked 2026-12-26:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/
- https://py.sdk.modelcontextprotocol.io/get-started/installation/

This ADR records a migration decision, not a claim that the v2 adapter or acceptance tests have been implemented.
