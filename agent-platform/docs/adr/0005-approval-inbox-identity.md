# ADR-0005: Approval inbox identity and decision boundary

- Status: Accepted — implementation is gated on an authenticated local operator session.
- Date: 2026-12-15
- Scope: MCP consequential-action approvals in `agent-platform/`.

## Context

The MCP host already creates opaque, exact-request-bound, expiring, single-use approval tickets and can persist their hashes in SQLite. The lifecycle and configuration APIs are loopback-only. The configuration UI intentionally cannot grant permissions or invoke tools.

A loopback address is a network boundary, not an operator identity. Any local process can generally make requests to a loopback HTTP service. Browser-origin checks and Host validation mitigate cross-origin browser access, but they do not authenticate a human decision-maker. Exposing an unauthenticated `approve(ticket)` route would let another local process race the operator or approve a consequential action without informed consent.

The current ticket is a bearer capability returned to the caller. The SQLite ledger stores only its hash and request digest; it does not retain a displayable, redacted action summary. Therefore a read-only inbox cannot safely show the operator what they are approving using the current persistence contract.

## Decision

Do not expose approval listing, approve, reject, or tool invocation over the browser API until all of the following exist:

1. A local operator identity/session established through a deliberate bootstrap flow; loopback peer checks alone are insufficient.
2. CSRF protection bound to that session, strict Origin/Host validation, secure cookie attributes, session expiry and revocation.
3. A durable approval record with an opaque non-bearer public ID, exact request digest, catalog fingerprint, locally assigned risk, creation/expiry timestamps, and a bounded human-readable action summary.
4. A redaction boundary that never stores or renders secret values, authorization headers, environment values or raw bearer tickets.
5. Approve/reject transitions that are atomic, authenticated, audited, idempotent at the API boundary, and incapable of widening the originally reviewed scope.
6. A final catalog-fingerprint and schema revalidation immediately before dispatch; no automatic retry after ambiguous remote writes.
7. Explicit display of server, tool, arguments summary, risk, destination and expected external effect. Unknown or malformed metadata is denied rather than guessed.

The existing host's ticket-based API remains an internal primitive. Do not treat possession of a ticket as proof of human identity. Keep external side effects disabled unless the full approval boundary is satisfied.

## Alternatives considered

| Option | Assessment |
|---|---|
| Add approve/reject routes protected only by loopback and Origin checks | Rejected. Local processes can call loopback; browser-origin controls do not establish operator identity. |
| Store a pending request in SQLite and render it immediately | Rejected as incomplete. Durable storage alone does not authenticate the reviewer, and current records contain no safe display summary. |
| Bootstrap a local operator session, CSRF-bound approval inbox and durable redacted records | Selected. It makes identity, display, audit and atomic decision boundaries explicit before browser access can authorize writes. |
| Require a separate native CLI approval command only | Viable interim fallback, but insufficient for the requested web product and still needs local-user binding and safe display. |

## Failure and adversarial cases

- A local process attempts to approve a ticket: reject without an authenticated operator session.
- A browser from another origin targets localhost: reject on Origin/Host mismatch and CSRF failure.
- A server changes its tool schema after the operator opens the inbox: invalidate the pending review using the catalog fingerprint.
- An approval expires or is replayed: atomic transition/consume fails; require a new review.
- The server returns malformed output or times out after a write: do not retry automatically; report ambiguous outcome and require reconciliation.
- Tool descriptions or arguments contain prompt injection: render as escaped, untrusted data; never execute or reinterpret it as policy.
- A secret appears in arguments: redact before persistence and UI rendering; if a faithful review cannot be shown without exposing it, deny approval and require a safer tool contract.
- Process restart or concurrent reviewers: SQLite transaction and unique state transition permit at most one successful decision/consumption.

## Verification required before enabling the UI

- Tests for unauthenticated local caller, remote peer, Origin/Host mismatch, CSRF failure, session expiry/revocation and session fixation.
- Two concurrent reviewers: exactly one decision succeeds.
- Replayed, expired, altered-argument and changed-catalog approvals are rejected.
- Secret-bearing arguments never appear in API responses, logs, audit events or persisted summaries.
- Browser renders untrusted descriptions and arguments as text, not HTML.
- Restart between request creation, approval and invocation preserves state without replay.
- Timeout after a consequential remote call does not trigger an automatic retry.
- MCP mock-server integration covers allow, deny, approval, malformed output, disconnect, cancellation, timeout and catalog invalidation.

## Consequences

- The existing configuration page remains configuration-only.
- No unauthenticated approval or invocation endpoint is added in this change.
- A real approval inbox is delayed until session identity and the durable review-record schema land together.
- This is a deliberate safety gate, not evidence that approval UX is implemented.
