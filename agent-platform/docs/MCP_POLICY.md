# MCP tool policy foundation

## Scope

This change adds a transport-independent, fail-closed policy primitive. It is not yet an MCP client or a complete approval service. Server-provided descriptions and annotations are untrusted metadata; an operator must classify risk and issue a local grant. Tool identity is the pair `(server_id, tool_name)`, never a display name alone.

## Decision model

- Missing, disabled, mismatched or insufficient grants are denied.
- Read calls may run only when the exact tool has a local read grant.
- Writes and consequential operations require a fresh approval for each exact invocation.
- Approval is bound to a canonical SHA-256 digest of server, tool and arguments. Any changed argument invalidates it. Production approval records must additionally include actor, expiry, task ID, nonce, and durable single-use consumption.
- Tool output is untrusted data, bounded before it can be considered by an agent. It must never be concatenated into system policy or treated as instructions.

## Design alternatives considered

1. Trust MCP `readOnlyHint`/annotations: convenient but a malicious server can lie; rejected as an authorization source.
2. Allow all discovered tools and rely on model judgment: compact UX but vulnerable to prompt injection and confused-deputy behavior; rejected.
3. Operator grants plus per-call approval for writes: more interaction, but permissions remain outside model control and can be audited; selected.

## Required follow-up before transport integration

- Bind grants to a server configuration fingerprint and protocol session; revoke on endpoint/command/environment changes.
- Validate arguments against the discovered JSON Schema, reject unknown fields where supported, cap payload sizes/depth, and handle malformed results.
- Enforce network egress allowlists outside the model; do not accept arbitrary remote URLs from tool arguments.
- Add durable approval storage with expiry and atomic single-use consumption to prevent concurrent replay.
- Redact configured secrets from errors, progress notifications and tool results before persistence.
- Implement cancellation/timeouts and reconnect with bounded backoff; never replay non-idempotent writes automatically.

Protocol compatibility target for the forthcoming host: MCP 2025-11-25, stdio and Streamable HTTP, with SDK version pinned in the dependency lock. Compatibility must be verified against official SDK conformance fixtures before claiming support.
