# ADR-0006: Versioned redacted approval-review record

- Status: Accepted as a persistence contract; not yet wired to the approval ledger or HTTP API.
- Date: 2026-12-15
- Scope: `agent-platform/` MCP approval review metadata.

## Context

ADR-0005 blocks browser approval until a human identity/session, CSRF protection, durable review data and audit are implemented together. The existing SQLite ledger intentionally stores only a ticket hash, request digest, expiry and state. It cannot safely render an approval inbox. The host's ticket is a bearer capability and must never become a public review identifier.

## Decision

Add `schemas/approval-review-v1.schema.json` as a strict JSON Schema 2020-12 contract for non-secret display metadata. It separates a random public identifier from the private bearer ticket and includes server/tool, locally assigned risk, bounded summary and destination, exact request digest, catalog fingerprint, timestamps and a finite state vocabulary. Unknown risk is explicit and must fail closed at policy evaluation; schema validity alone does not authorize a tool.

The record MUST NOT contain raw tool arguments, raw tool descriptions, prompts, results, credentials, environment values, authorization headers or approval tickets. Summary and destination must be produced by trusted local policy from bounded allowlisted fields, escaped as text in UI, and redacted before persistence. If a safe, useful summary cannot be produced, the request is not eligible for browser approval.

The schema is a contract only. No route, invocation capability or human approval permission is enabled by this commit. A later migration must preserve existing ticket semantics, add durable records transactionally with ticket issuance, and invalidate records on catalog fingerprint changes.

## Alternatives considered

| Approach | Trade-off |
|---|---|
| Persist raw arguments and redact only at display time | Rejected: secrets remain at rest and can leak through logs, exports or future endpoints. |
| Store only a digest and ask the operator to approve an opaque action | Rejected: consent is uninformed; there is no meaningful action/destination display. |
| Persist a bounded, locally generated summary plus digests and fingerprint | Selected: supports review without storing bearer material or raw arguments; requires conservative summary generation. |
| Keep all approval in an in-memory CLI | Safe interim option but loses restart recovery and does not satisfy the web workflow requirement. |

## Invariants and failure handling

- Public IDs are not bearer credentials and cannot approve or invoke.
- Request digest and catalog fingerprint are immutable for the lifetime of a review.
- Unknown risk, missing destination, invalid summary, schema mismatch or failed redaction denies approval.
- Expiry and state transitions must be atomic; concurrent decisions yield at most one winner.
- Changed tool schema/catalog invalidates the review and requires a new human decision.
- An ambiguous remote write timeout is never retried automatically.
- UI renders all server-provided text as text, never HTML or executable markup.

## Verification gate before exposure

Add schema-validation tests for missing/extra fields, bounds, malformed digests, invalid states, and unknown risk. Add property tests proving bearer tickets, secrets, raw arguments and tool output cannot enter persisted records or API responses. Test transaction rollback between record and ticket creation, restart recovery, expiry, replay, catalog invalidation, two concurrent reviewers, unauthenticated local processes, CSRF, Origin/Host mismatch, session revocation and XSS payload rendering. Only then may authenticated inbox and decision routes be considered.

## Consequences

The contract is versioned and reviewable independently of SQLite migrations. It does not itself implement persistence, redaction, authentication, audit, or approvals. Existing invocation remains unavailable over HTTP. No GitHub MCP credentials/server are configured.
