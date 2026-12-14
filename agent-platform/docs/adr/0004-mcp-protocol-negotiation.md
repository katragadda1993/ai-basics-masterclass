# ADR-0004: MCP protocol negotiation and approval boundary

- Date: 2026-12-15
- Status: Accepted
- Scope: agent-platform/

## Context

MCP has a modern 2026-07-28 stateless era alongside legacy 2025-11-25 handshake-era servers. The product must connect to user-selected local and remote servers without assuming one protocol revision. MCP metadata and tool outputs are untrusted, while external writes can be irreversible.

## Alternatives considered

1. Pin only the newest protocol. This simplifies the client but excludes existing user servers.
2. Implement protocol negotiation and transports ourselves. This duplicates security-sensitive SDK behavior and increases parser, cancellation and compatibility risk.
3. Use the official MCP Python SDK 2.x with automatic modern/legacy negotiation, then enforce local authorization outside the SDK. Selected.
4. Support only a curated remote integration. This is simpler but violates the user-defined server requirement.

## Decision

Use the official SDK 2.x client and automatic protocol-era negotiation. Use stdio for local process integrations and Streamable HTTP for remote integrations. Keep host authorization independent from server-provided annotations. The host validates current schemas, applies locally assigned grants, binds approvals to a deterministic catalog fingerprint and exact invocation, and consumes one-time approvals before dispatch.

Do not expose a browser-facing invocation or approval-decision API until authenticated operator identity, CSRF protection, effective grant ownership and audit identity are implemented. Configuration CRUD is not permission to invoke a tool.

## Consequences and falsification

- Existing 2025-era MCP servers remain usable through SDK fallback.
- New 2026-era servers can use the stateless request protocol without a parallel in-house implementation.
- SDK behavior still requires end-to-end tests against both protocol eras and the actual installed lockfile.
- A server schema change invalidates the previous approval; an ambiguous write timeout requires operator reconciliation, never automatic replay.
- Revisit if conformance tests show SDK negotiation or cancellation behavior incompatible with a required server, or if SDK support changes.

## Security review

The MCP server is an untrusted deputy, not an authority. Its tool names, descriptions, annotations, schemas, resource content and result text cannot create grants. Tool invocation remains blocked by default without a local grant. Remote writes, PR creation, message sending, publishing, deletion and deployments require exact per-invocation human approval. No credentials are stored in source or model-visible context.
