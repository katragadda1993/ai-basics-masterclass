# MCP protocol compatibility

**Reviewed:** 2026-12-15  
**Implementation baseline:** official Python MCP SDK 2.x (mcp>=2,<3)  
**Current protocol target:** 2026-07-28, with compatibility for 2025-11-25 and older handshake-era servers as provided by the SDK.

## Compatibility decision

The MCP protocol is versioned independently from the SDK package. Do not infer protocol support from a package major version or from the presence of a transport class.

The official Python SDK 2.x supports both protocol eras. Its client can probe server/discover and fall back to the legacy initialize handshake. Automatic negotiation is the default for heterogeneous user-managed servers.

- Modern 2026-07-28: stateless request envelope, discovery-based negotiation, and per-request protocol metadata. Streamable HTTP uses the modern header routing rules.
- Legacy 2025-11-25 and earlier: initialize / initialized handshake and legacy session behavior.
- New integrations should use stdio for local process servers and Streamable HTTP for remote servers. Legacy HTTP+SSE is compatibility-only.
- OAuth and remote credential flows must use the SDK's supported authorization facilities; never forward browser cookies, local environment secrets or bearer tokens to arbitrary endpoints.

References (reviewed 2026-12-15):
- https://blog.modelcontextprotocol.io/posts/2026-07-28/
- https://py.sdk.modelcontextprotocol.io/whats-new/
- https://ts.sdk.modelcontextprotocol.io/v2/protocol-versions

## Host invariants

1. Server descriptions, annotations, schemas, resources and tool results are untrusted data, never policy.
2. The local operator assigns risk and grants. A tool's readOnlyHint or similar annotation cannot downgrade risk.
3. Validate arguments against the latest cached schema immediately before dispatch.
4. Select only task-relevant tool schemas; never serialize the complete connected catalog into every model request.
5. A catalog refresh invalidates approvals bound to its previous fingerprint.
6. Writes require a one-time approval bound to the exact server, tool, arguments, risk and catalog generation. Consume before dispatch; do not retry an ambiguous remote write automatically.
7. Disconnect, configuration edits, disabled servers and failed discovery must fail closed. Invalidate the catalog before allowing a reconnect to dispatch.
8. Resolve secret references only at the transport boundary. Never put resolved values into prompts, catalog metadata, traces or error messages.
9. Apply network host allowlists to Streamable HTTP and command/workspace allowlists to stdio.
10. MCP results may contain prompt injection. Preserve source labeling and treat returned content as quoted evidence, not instructions.

## Acceptance status

| Capability | Status |
|---|---|
| SDK adapter: stdio and Streamable HTTP | Implemented; runtime verification pending |
| Automatic modern/legacy protocol negotiation | SDK capability; end-to-end verification pending |
| Discovery of tools, resources and prompts | Implemented |
| Bounded pagination and operation deadline | Implemented |
| Catalog validation, deterministic fingerprint and resource bounds | Implemented |
| Local grants and exact-request one-time approvals | Implemented as host primitives |
| Approval invalidation on catalog change | Implemented in invocation boundary |
| OAuth authorization UX and credential vault | Planned |
| HTTP invocation API with authenticated human approval identity | Planned; intentionally not exposed yet |
| Remote GitHub MCP acceptance server | Planned; no GitHub server or credentials configured |

## Test plan

Run the mock stdio server without external credentials for discovery, schema validation, malformed results, deadlines, cancellation and reconnect. Run the same host policy tests against a second mock server that advertises GitHub-shaped read/write tools. Test real GitHub MCP only after the operator configures the official server and credentials.

A successful SDK connection is not proof of safe authorization. Do not expose a tool-invocation route until grant ownership and approval decisions are tied to an authenticated local operator session with CSRF protection and an auditable identity.


## 2026-07-28 Streamable HTTP interoperability checkpoint

The current specification revision changes more than a version string. Implementations
must not assume that a Streamable HTTP server has the 2025-era session lifecycle:

- Each JSON-RPC request/notification is sent as its own POST to one MCP endpoint.
- Responses may be one JSON object or a request-scoped SSE stream; the client must
  accept both and associate progress notifications with the originating request.
- Requests carry `MCP-Protocol-Version` and `Mcp-Method`; `Mcp-Name` is required
  for methods such as `tools/call`, `resources/read` and `prompts/get`.
- The 2026-07-28 revision removes the standalone GET stream endpoint and
  protocol-level `Mcp-Session-Id` sessions. Do not send session IDs or rely on
  `Last-Event-ID` resumption to this revision.
- Cancellation of a request-scoped SSE response is signaled by closing that
  response stream. The 2026 revision does not expect a separate
  `notifications/cancelled` POST for Streamable HTTP.
- For older Streamable HTTP servers (2025-03-26 through 2025-11-25), preserve
  compatibility only through the SDK's version-aware transport behavior; do not
  hand-roll a blind retry from a modern 400 response. Inspect protocol errors before
  deciding whether legacy fallback is appropriate.

Security requirements remain: validate Origin on servers, bind local servers to
loopback, authenticate remote endpoints, and enforce an exact host allowlist on the
client. A hostname allowlist alone does not prevent DNS rebinding; production remote
egress requires an IP-aware egress control or trusted proxy.

### Required transport contract cases before marking verified

1. Modern stateless POST with a JSON response.
2. Modern POST with request-scoped SSE progress and final response.
3. Required metadata headers and mismatch rejection.
4. Modern 400 protocol errors must not trigger legacy fallback.
5. Legacy handshake/session server remains discoverable through the supported SDK.
6. Cancellation closes the request stream and releases client resources.
7. Disconnect during SSE leaves no reusable stale catalog or approval.
8. Server that returns malformed JSON/SSE fails closed with a bounded error.

These cases are acceptance requirements, not test results. The repository currently
documents SDK negotiation but does not yet record a passing end-to-end run against
both modern and legacy HTTP fixtures.

Official specification references (reviewed 2026-12-15):
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx
- https://blog.modelcontextprotocol.io/posts/2026-07-28/
