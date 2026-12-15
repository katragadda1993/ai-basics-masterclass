# MCP 2026-07-28 protocol adoption notes

**Reviewed:** 2026-12-16  
**Compatibility target:** official MCP specification revision `2026-07-28`; legacy `2025-11-25` servers remain an explicit interoperability target.

## Why this matters

The current specification changes more than a version string. The modern core is stateless at the protocol layer: requests carry protocol-version and client-capability metadata, and clients must not depend on the old initialize/initialized handshake or a session identifier for ordinary Streamable HTTP operation. The specification also formalizes discovery, per-request capability negotiation, list-result caching, extensions, and authorization hardening. A client that merely changes its advertised version while retaining old session assumptions is not a correct implementation.

Primary sources:
- [2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28)
- [2026-07-28 changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- [2026-07-28 versioning](https://modelcontextprotocol.io/specification/2026-07-28/learn/versioning)
- [Official release announcement, 2026-07-28](https://blog.modelcontextprotocol.io/posts/2026-07-28/)

## Required client behavior for this product

1. Keep protocol negotiation inside the official SDK. Do not implement a second JSON-RPC handshake or transport stack in application code.
2. Treat `server/discover` and its returned server identity/capabilities as untrusted input. Capability declarations describe what a server offers; they do not grant local permission to invoke it.
3. Send protocol version and client capabilities in the request metadata required by the negotiated protocol era. Do not infer capabilities from a previous request.
4. For Streamable HTTP, do not require sticky sessions or send the removed `Mcp-Session-Id` header when speaking the stateless revision. Preserve legacy behavior only when the SDK has negotiated a legacy server.
5. Cache list results only according to the server's declared cache lifetime and a local upper bound. Invalidate immediately on reconnect, server identity change, explicit refresh, or changed capability/catalog fingerprint. Never let cache lifetime grant permission.
6. Continue bounded cursor pagination for tools, resources and prompts. Detect repeated cursors, enforce total item/byte/deadline limits, and preserve the last known-good catalog if a refresh fails.
7. Keep consequential operations behind the local policy and one-time approval boundary. MCP authorization/OAuth authenticates access to a remote server; it does not replace the product's user intent, workspace grants or human approval.
8. Do not newly adopt deprecated Roots, Sampling, Logging or legacy HTTP+SSE behavior for new product features. Existing interoperability may remain where the SDK supports it, but it must be clearly labeled and tested. Prefer Streamable HTTP for remote connections.

## Compatibility matrix

| Server/protocol era | Client behavior | Product status |
|---|---|---|
| 2026-07-28 stateless core | SDK-managed per-request metadata and stateless Streamable HTTP | Intended target; runtime conformance not yet demonstrated |
| 2025-11-25 handshake | SDK-managed legacy initialization/session behavior | Compatibility target; runtime conformance not yet demonstrated |
| Older legacy HTTP+SSE | Do not select for new integrations | Deprecated path; support not claimed |
| Optional extensions (Tasks, MCP Apps, etc.) | Negotiate only when both peers advertise support; isolate behind feature flags | Planned; not implied by core SDK transport support |

## Three implementation choices considered

- **Pin only the newest protocol revision:** rejected because existing deployments may still expose the 2025-11-25 revision.
- **Hand-roll version detection and transport headers:** rejected because it duplicates security-sensitive protocol behavior and is likely to drift.
- **Use the official SDK's supported negotiation and transports, then apply independent local policy:** selected. This keeps protocol mechanics in the maintained SDK while preserving local authorization as a separate trust boundary.

## Failure and recovery requirements

- **Version mismatch:** surface a typed, sanitized compatibility error; do not silently downgrade outside SDK negotiation.
- **Server disconnect/reconnect:** mark the connection unavailable, invalidate its catalog generation and require fresh discovery before any tool selection.
- **Expired cache:** refresh with bounded pagination and deadline; retain the previous snapshot for diagnostics but do not dispatch against a stale generation after reconnect.
- **Repeated/malformed cursor:** abort discovery, keep the last valid catalog, and emit a bounded protocol-failure trace.
- **Hostile server metadata:** enforce byte, depth, node and item budgets before canonicalization/schema validation; treat descriptions as data, never instructions.
- **Ambiguous remote write timeout:** do not retry automatically. The remote operation may already have committed; inspect remote state and require fresh approval.
- **OAuth failure:** do not log tokens or authorization headers. Surface a redacted auth-required state and never copy secrets into model context.

## Verification required before claiming support

The existing SDK adapter and local stdio fixture are useful foundations, but they do not prove the modern HTTP protocol or two-server acceptance matrix. Add runtime contract tests for both protocol eras, Streamable HTTP stateless request metadata, capability negotiation, TTL-bounded list caching, pagination, reconnect invalidation, malformed discovery, cancellation, deadlines and authorization failures. Run them against the exact locked SDK version. Record actual server and SDK versions in test output.

Until those tests run, mark this protocol revision **targeted / runtime verification pending**, not fully supported. A local GitHub MCP server is not configured by this document.
