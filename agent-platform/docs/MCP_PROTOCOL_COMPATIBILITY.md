# MCP protocol compatibility and migration

**Review date:** 2026-12-27  
**Purpose:** State exactly which MCP protocol generations the current host supports. This is an implementation contract, not a claim of complete conformance.

## Compatibility snapshot

| Path | Protocol | State | Boundary |
|---|---|---|---|
| Official Python SDK adapter in `mcp/http_client.py` | `2025-11-25` | Experimental | Production dependency remains pinned to SDK `mcp==1.30.1`; stateful initialize/session handshake. |
| HTTPX stateless adapter in `mcp/stateless_http.py` | `2026-07-28` | Experimental | Limited stateless JSON/SSE path, tools/list pagination and tools/call; not full protocol conformance. |
| stdio SDK adapter | SDK v1 / legacy handshake | Experimental | Lifecycle and tool access only; no demonstrated 2026 stateless stdio negotiation. |
| Official Python SDK v2 | `2026-07-28` era | Isolated experiment | `experiments/mcp-sdk-v2/` pins `mcp==2.4.1`; not integrated into the production dependency graph. |

## Current upstream status (checked 2026-12-27)

The official Python SDK release page lists **v2.4.1**, released 2026-12-21, as the current v2 release. It includes bounded JSON decoding, elicitation-list handling and Rich logging. The v2.4.0 release (2026-12-18) added a batteries-included OAuth client, provisional Skills support and extension/middleware APIs; it also dropped Python 3.10 support. SDK v2 is the stable/current line; v1 is maintenance-only and receives critical security fixes.

The production package intentionally remains on `mcp==1.30.1` for now. This is the newest v1 maintenance pin recorded by this repository, not the newest SDK overall. The isolated v2 probe pins 2.4.1 and requires Python 3.11+, so it does not silently alter production transport behavior.

References:
- [Official SDK releases](https://github.com/modelcontextprotocol/python-sdk/releases)
- [SDK v2 installation and compatibility](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/get-started/installation.md)
- [SDK v2 documentation](https://py.sdk.modelcontextprotocol.io/v2/)
- [SDK roadmap and known gaps](https://github.com/modelcontextprotocol/python-sdk/blob/main/ROADMAP.md)

## Why the protocol distinction matters

The 2026-07-28 protocol removes the prior initialize handshake and HTTP session IDs for modern Streamable HTTP. Requests carry protocol/client metadata per request; `server/discover` is the discovery path. The v2 client negotiates by probing discovery and falling back to the legacy initialize handshake for older peers. SDK package version and negotiated protocol version are separate facts.

Do not update the legacy adapter's protocol constant or send a newer protocol header to make it appear compatible. The SDK's actual wire behavior must match the declared protocol revision.

## Migration alternatives considered

1. **Upgrade the entire host to SDK v2 immediately.** Rejected for this slice: v2 changes the client API and transport stack; combining that with approval-boundary changes increases regression risk.
2. **Keep only SDK v1 indefinitely.** Rejected as the target: it leaves modern protocol behavior and current OAuth integration unavailable.
3. **Keep a clearly isolated dual-track transition.** Selected: preserve tested legacy interoperability while the v2 probe validates current SDK behavior independently.

## Required migration gates

Before replacing the production SDK-v1 transport:

- Pin an exact reviewed v2 release and generate a reproducible transitive lockfile.
- Implement v2 HTTP client construction with secret-backed headers, timeouts, TLS policy and enforced egress controls; v2 uses `httpx2` transport types, not v1 `httpx` clients.
- Test both 2025-era and 2026-07-28 peers; never infer protocol support from package version alone.
- Verify tools, resources, prompts, pagination, progress, cancellation, reconnect behavior and malformed responses against local fixtures.
- Verify OAuth storage/refresh and scope behavior before enabling remote OAuth; do not assume the presence of an SDK API means the product has integrated it.
- Run the complete MCP security suite: unauthorized writes, approval replay, secret redaction, timeout, cancellation, server disconnect/reconnect and catalog invalidation.
- Update the compatibility matrix only from executed test evidence.

## Network and invocation security

A hostname allowlist is not DNS-rebinding protection. The legacy SDK adapter rejects DNS-name endpoints because it lacks an application-enforced connection-time DNS pinning hook. The separate stateless adapter requires a trusted egress proxy that enforces resolved-IP and redirect policy; that deployment boundary and live tests remain outstanding. HTTPS and a hostname allowlist alone do not close the DNS time-of-check/time-of-use gap.

Treat server descriptions, annotations, resources and tool output as untrusted. Server annotations never grant permissions. All writes must continue through authenticated operator grants, schema validation, single-use approval tickets and mandatory pre-write audit. Protocol migration must not weaken that boundary.

## Current limitations

- Official GitHub MCP server is not configured or authenticated by this repository.
- OAuth lifecycle is not integrated into the product.
- Resources/prompts/subscriptions and reconnect supervisor are incomplete in the production registry.
- The v2 probe is read-only and isolated; it does not establish production v2 support.
- No runtime conformance or local test results are claimed by this document.
