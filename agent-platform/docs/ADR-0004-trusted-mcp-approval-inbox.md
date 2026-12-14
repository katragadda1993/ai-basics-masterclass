# ADR-0004: Trusted MCP approval inbox boundary

- Status: accepted design; implementation pending
- Date: 2026-12-14
- Scope: local MCP invocation approvals only

## Context

The invocation host already issues opaque, single-use tickets bound to the canonical arguments, catalog fingerprint and locally assigned risk. The SQLite ledger stores only a ticket hash, request digest, expiry and state. This is a good dispatch boundary, but it is not yet an operator approval experience: there is no trustworthy inbox that shows what is being approved, who decided, or an auditable decision record. Do not expose the existing approve/reject methods through an unauthenticated HTTP route merely to make the feature appear complete.

Loopback is a network boundary, not an identity boundary. Any local process able to reach the port may be able to make requests. Browser Origin/Host checks mitigate cross-origin browser requests but do not authenticate a human operator or stop local malware.

## Alternatives considered

1. **Expose approve/reject by ticket ID over the existing loopback API.** Rejected. Opaque IDs are bearer capabilities; browser access is not user identity, and the operator sees no meaningful action scope.
2. **Store complete raw arguments and render them in the inbox.** Rejected. Arguments can contain personal data, credentials, source code, or prompt-injection strings. Persisting and rendering them expands the secret and stored-XSS surface.
3. **Persist bounded, redacted action metadata separately from the exact request digest, then require an authenticated local operator decision.** Selected. The UI can show server, tool, locally assigned risk, a safe summary, argument key/type outline, expiry, and digest suffix without treating remote descriptions or values as trusted UI content. Approval remains bound to the full canonical request digest and catalog fingerprint.

## Required implementation contract

1. Extend the approval record with a random public approval ID distinct from the bearer ticket hash; server ID, tool name, locally assigned risk, catalog fingerprint, created/expiry timestamps, state, and a bounded safe argument outline. Never persist the bearer ticket or raw argument values.
2. Construct the outline locally from the validated argument object. Include only key names and JSON value types, cap key count, key length and nesting depth, and redact key names matching credential/secret/token/password/private-key patterns. Do not include MCP tool descriptions, annotations, server output, or argument values in HTML.
3. Keep the full request digest and ticket hash private to the ledger. The approval decision must update only a pending, unexpired row and record a local operator identity reference and decision timestamp. Rejection is terminal.
4. The approve operation must require a local authenticated operator session with CSRF protection and same-origin validation. Loopback checks remain defense in depth, not authentication. Until a real identity mechanism exists, the approval UI must be read-only and the host must continue to deny writes without a separately approved ticket.
5. On dispatch, atomically consume the approved ticket once, revalidate the schema and current catalog fingerprint, and fail closed on any mismatch. Never retry an ambiguous remote write automatically.
6. Audit only event ID, approval ID, decision, operator reference, server/tool identifiers, risk, digest suffix, timestamps and outcome. Do not log tickets, raw arguments, secrets or raw tool output.
7. Expiry, restart, concurrent approve attempts, duplicate submissions, catalog refresh, grant revocation, malformed metadata and database migration must have negative tests. Migrations must preserve existing pending tickets safely; if a safe migration cannot be proven, invalidate old pending tickets and require fresh approval.

## Acceptance criteria

- A pending write displays an exact server/tool/risk and safe argument outline before a human can decide.
- No unauthenticated route can approve or reject.
- Two concurrent decisions yield exactly one successful transition.
- A decision cannot authorize different arguments, a changed catalog, another server, another tool, or a different risk class.
- A rejected, expired, consumed or pre-migration ticket cannot dispatch.
- UI rendering treats all server-controlled strings as text, never trusted HTML.
- Secret fixtures are absent from database rows, API responses, logs and exported audit events.
- An approval decision and subsequent invocation are correlated by a durable audit identifier.
- No consequential operation is enabled until these criteria and the focused MCP acceptance suite pass.

## Recovery and operational notes

If the process exits after approval but before dispatch, the durable ticket remains approved until expiry; a resumed invocation may consume it only if the exact digest and catalog fingerprint still match. If the remote operation times out after dispatch, mark the outcome ambiguous, inspect remote state, and require a fresh approval before another attempt. Do not infer failure from a client timeout.

## Release gate

This ADR is not evidence of implementation. The current application has durable hash-only tickets and host-level approve/reject methods, but no trusted operator identity, inbox API/UI, action metadata or decision audit. Consequential MCP writes remain blocked for real workflows.
