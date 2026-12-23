# MCP protocol compatibility and migration

**Review date:** 2026-12-23  
**Purpose:** State exactly which MCP protocol generations the current host supports. This document is an implementation contract, not a claim of complete conformance.

## Compatibility snapshot

| Path | Protocol | State | Important boundary |
|---|---|---|---|
| Official Python SDK adapter in `mcp/http_client.py` | `2025-11-25` | Experimental | SDK `mcp==1.30.0`; stateful initialize/session handshake. It must not advertise itself as a 2026 stateless client. |
| HTTPX stateless adapter in `mcp/stateless_http.py` | `2026-07-28` | Experimental | Implements a deliberately limited stateless JSON/SSE request path, tools/list pagination and tools/call. Not full protocol conformance. |
| stdio SDK adapter | SDK v1 / legacy handshake | Experimental | Lifecycle and tool access only; no demonstrated 2026 stateless stdio negotiation. |
| Current upstream Python SDK v2 | `2026-07-28` era | Not integrated | Migration requires the v2 client API and its `httpx2` transport dependency. |

## SDK-v1 DNS egress boundary (2026-12-20)

The SDK-v1 HTTP adapter now rejects every DNS-name endpoint, even when its hostname is explicitly allowlisted. A hostname allowlist does not bind the resolved destination address and is not a DNS-rebinding defense. The pinned SDK-v1 transport currently has no application-enforced connection-time DNS pinning hook, so accepting a remote hostname would overstate the security boundary.

Literal IP endpoints remain subject to the existing exact-host and special-use address checks. Literal loopback HTTP is retained for local fixtures; explicitly allowlisted private HTTPS IP endpoints remain possible but still require deployment network policy. For remote DNS-name endpoints, use the separate experimental stateless adapter only with a trusted egress proxy that enforces resolved-IP and redirect policy. This is a deliberate availability trade-off: the SDK-v1 adapter cannot currently connect to ordinary remote DNS hosts.

## Why the distinction matters

The official MCP `2026-07-28` revision removes the protocol-level initialize handshake and HTTP session IDs for Streamable HTTP. Requests carry protocol/client metadata per request, and servers expose `server/discover` for capability/version discovery. The modern Streamable HTTP transport uses POST requests; request-scoped SSE is closed to cancel that request. The previous standalone GET event stream and session DELETE lifecycle do not apply to this revision.

The current repository's SDK-v1 adapter is intentionally pinned to protocol `2025-11-25`. Do not update its constant or send a newer protocol header to make it appear compatible: the SDK's actual wire behavior must match the declared version.

The separate stateless adapter is an experimental compatibility bridge. It is not a substitute for the full current SDK. In particular, the repository still needs complete discovery/version negotiation, subscription lifecycle, resource and prompt APIs, OAuth lifecycle, and integration through the production registry/connection factory before it can claim broad 2026-07-28 support.

## Current upstream SDK status (checked 2026-12-20)

The official Python SDK documentation now identifies **v2 as the stable release line**. The v2 client probes `server/discover` and can fall back to the legacy `initialize` handshake for older peers; therefore the application should use the SDK's negotiated client rather than maintain a hand-written protocol-version guess. SDK package version and negotiated MCP protocol version remain separate concepts. The upstream roadmap also notes that the Tasks extension and a small number of optional OAuth mechanisms are not yet implemented in v2, so those capabilities must remain explicitly unavailable until independently verified.

References: [Python SDK v2 installation and compatibility](https://py.sdk.modelcontextprotocol.io/v2/), [What's new in v2](https://py.sdk.modelcontextprotocol.io/whats-new/), [SDK roadmap and known gaps](https://github.com/modelcontextprotocol/python-sdk/blob/main/ROADMAP.md).

## Migration alternatives considered

1. **Upgrade the entire host to Python SDK v2 immediately.** This offers one current implementation, but is a high-blast-radius migration: v2 changes the client entry point, transport factory name, stream tuple shape and HTTP client dependency/API. It could regress the existing approval and transport lifecycle boundary if combined with unrelated changes.
2. **Keep only the SDK-v1 adapter.** This minimizes change but leaves the host on the older stateful protocol and cannot satisfy current stateless HTTP behavior.
3. **Keep an explicitly labelled dual-track transition, then migrate the SDK adapter in a focused compatibility slice.** Selected for this iteration. It preserves existing v1 interoperability while preventing a false conformance claim; the stateless adapter remains isolated and experimental until its missing lifecycle/features are tested.

## Required migration gates

Before replacing the SDK-v1 transport:

- Pin an exact, reviewed Python SDK v2 release and its transitive dependency lock.
- Implement a custom `httpx2.AsyncClient` construction path for secret-backed headers, timeout policy, TLS trust configuration and network egress policy.
- Preserve same-origin redirect restrictions and add redirect/credential-leak regression tests.
- Add protocol-version negotiation tests for both 2025-11-25 and 2026-07-28 peers; never infer support from a package version alone.
- Verify tools, resources, prompts, pagination, request-scoped progress, cancellation, reconnect behavior and malformed responses against local fixtures.
- Run the complete MCP security suite, including unauthorized writes, approval replay, secret redaction, timeout and server disconnect/reconnect.
- Update the compatibility matrix only from executed test evidence.

## Network security note

An exact hostname allowlist is not sufficient protection against DNS rebinding. The legacy SDK adapter currently documents deployment-level egress controls and connection-time address pinning as outstanding. The experimental stateless adapter also does not pin DNS resolution. Do not expose either remote adapter to untrusted endpoint configuration until a policy-enforcing resolver/transport or an equivalent network egress boundary is deployed. HTTPS and a hostname allowlist alone do not close the DNS time-of-check/time-of-use gap.

Local HTTP remains restricted to literal loopback IP addresses. Remote OAuth and credential lifecycle are not implemented by this document.

## Operator rule

Treat server descriptions, annotations, resources and tool output as untrusted. Tool risk is assigned by the operator, not inferred from server annotations. All writes continue through the existing authenticated grant, schema validation, approval-ticket and mandatory pre-write audit path. Protocol negotiation must never weaken that invocation boundary.

## Upstream references

- [MCP 2026-07-28 changelog](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx)
- [MCP Streamable HTTP 2026-07-28](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx)
- [Python SDK client transports](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/client/transports.md)
- [Python SDK migration notes](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md)
- [Python SDK cross-origin redirect security advisory](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-5h93-6whr-6q8j)

## Upstream SDK status reviewed 2026-12-20

The official Python SDK documentation identifies v2 as the current stable line, with Python 3.11+ and the 2026-07-28 protocol revision. The published v2.4.0 release is dated 2026-12-18. SDK v1 remains a maintenance line for critical fixes, but is not the current feature line. The v2 migration is not a safe dependency-only bump: the documented migration changes client APIs and moves Streamable HTTP transport to `httpx2`. Keep the existing `mcp==1.30.0` adapter pinned to its explicitly documented legacy protocol until a dedicated port and contract suite are complete; do not resolve to v2 implicitly.

References:
- [Official Python SDK installation and v2 status](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/get-started/installation.md)
- [Official v1-to-v2 migration guide](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/migration.md)
- [SDK v2 What's New](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/whats-new.md)


## Upstream SDK status reviewed 2026-12-23

The official Python SDK release history (checked 2026-12-23) lists **v2.4.1**, released
2026-12-21, as the newest v2 release. Its release notes describe bounded JSON
decoding, bounded elicitation lists and Rich logging. The v2 documentation
identifies v2 as the current stable SDK line and requires Python 3.11+.
The v1 line is in maintenance mode and receives critical fixes/security
patches; it is not the current feature line.

The application remains pinned to **mcp==1.30.0** because the current
production adapter is written against the v1 client/transport API and declares
legacy protocol 2025-11-25. This is a deliberate compatibility pin, not a
claim that v1 is current or that v2 is unsupported by the MCP ecosystem.
Do not change the dependency or protocol constant independently. The v2 port
must pass the migration gates above and a generated, reviewed lockfile before
the application switches.

References:
- [Official SDK v2.4.1 release notes](https://github.com/modelcontextprotocol/python-sdk/releases)
- [Official SDK v2 documentation](https://py.sdk.modelcontextprotocol.io/v2/)
- [Official installation and v1 maintenance guidance](https://py.sdk.modelcontextprotocol.io/get-started/installation/)
