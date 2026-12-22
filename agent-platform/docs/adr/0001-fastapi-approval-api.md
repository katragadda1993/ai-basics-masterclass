# ADR-0001: FastAPI for the approval HTTP surface

Date: 2026-12-22
Status: Accepted for the first application/API vertical slice

## Context

The MCP approval store already provides durable operator-scoped inbox queries and
transactional approve/reject audit events. The repository had no web framework
or authenticated browser session boundary. Exposing the store directly would
trust a caller-supplied operator ID and would be unsafe.

## Alternatives

1. **FastAPI** — selected. Typed request validation, dependency injection for a
   host-owned verified session, OpenAPI contracts and straightforward ASGI
   integration tests. Pin the exact release; keep the router independent of any
   assumed login provider.
2. **Starlette directly** — viable and smaller, but requires hand-written
   validation and more manual API contract plumbing for the same route surface.
3. **stdlib HTTP server / custom ASGI** — rejected because it adds bespoke
   request parsing, concurrency and security surface without improving the
   product's local-first requirements.

## Decision and security invariants

- The application owns authentication and session lifecycle.
- A trusted dependency returns an immutable `ApprovalSession`; request JSON,
  query parameters and arbitrary headers never determine operator identity.
- Approve/reject require a session-bound HMAC CSRF token in
  `X-CSRF-Token`.
- Pending and audit queries are always filtered by the session operator.
- Decision bodies reject extra fields. Ticket, arguments and hashes never enter
  model context; arguments/hashes are not returned by the inbox.
- Existing SQLite transactions persist the decision and audit event atomically.
- The router is not deployable until a real session middleware, secure cookie
  policy, HTTPS, rate limiting and application factory are supplied.

## Consequences

FastAPI is pinned as a direct dependency. The first API router is reusable and
testable, but is not represented as a complete login system or finished web UI.
