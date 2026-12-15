# ADR-0006: Local operator bootstrap and browser session

- Date: 2026-12-15
- Status: Proposed implementation contract; no session or approval endpoint is enabled by this ADR.
- Scope: `agent-platform/` local operator authentication required by ADR-0005.

## Decision boundary

The browser approval inbox must authenticate a local human, not merely a process able to reach loopback. This ADR defines the smallest acceptable first implementation. It does not authorize turning on approval or tool-invocation routes until its negative tests and the ADR-0005 review-record requirements pass.

## Alternatives

1. **Loopback + Origin checks only — rejected.** Any local process can call loopback; browser checks are not caller identity.
2. **Shared static API key in a cookie or environment variable — rejected as the primary operator flow.** It is replayable, awkward to rotate, and commonly leaks into shell history, process listings, browser storage or diagnostics.
3. **One-time terminal bootstrap + password-authenticated server-side session — selected.** The operator deliberately initializes access from the host terminal; the server stores only password hashes and session-token hashes. Browser state is revocable and never becomes a tool grant.
4. **External identity provider — deferred.** Useful for multi-user/network deployments, but it introduces outbound identity dependencies and conflicts with the local-only default.

## Required implementation contract

### Bootstrap

- Provide an explicit CLI command such as `agent-platform auth bootstrap`; never create a default username/password.
- Require a TTY for bootstrap. Generate a high-entropy, short-lived, single-use bootstrap challenge and print it once. Do not put it in shell history, URL query parameters, application logs or browser local storage.
- Bind bootstrap to loopback and require the operator to enter the challenge in the browser. Consume it atomically and expire it quickly (target 5 minutes).
- Require a strong operator password; store only an Argon2id hash with parameters recorded for future rehashing. Never log the password or challenge.
- Disable bootstrap after first successful initialization. Recovery/reset must require a fresh explicit terminal action and revoke every existing session.

### Session

- Generate at least 256 bits of random session entropy. Store only a keyed/hash representation server-side; never use the session identifier as a bearer approval ticket.
- Cookie: `HttpOnly`, `SameSite=Strict`, `Path=/`, finite `Max-Age`, and `Secure` whenever HTTPS is used. Do not put session material in localStorage, URLs or JavaScript-readable state.
- Rotate the session identifier after login, password change and privilege-boundary transitions. Revoke on logout, reset and expiry. Enforce idle and absolute lifetime limits.
- Store a session record with creation, last-seen, expiry, revocation and credential-version fields. Validate on every protected request.
- Require a synchronizer CSRF token tied to the session for every state-changing browser request. Compare in constant time. Also enforce exact same-origin Origin/Host validation; missing Origin is not sufficient authorization for browser mutation.
- Do not treat CORS as CSRF protection. Do not accept wildcard origins or forwarded-host headers unless a separately reviewed trusted-proxy mode is configured.
- Bind the service to loopback by default. Network exposure remains unsupported until a separate deployment identity and TLS design is reviewed.

### Authorization separation

- Authentication establishes the operator identity only. It does not create MCP tool grants.
- Tool permissions remain explicit, per-server/per-tool local grants. Consequential actions still require a separate exact-scope approval decision.
- The inbox must display the durable, redacted review record defined in ADR-0005. Never reconstruct the approval summary from a bearer ticket or model-generated prose.
- Approval and rejection must be atomic, auditable, expiry-aware and single-decision. The final catalog fingerprint, schema and grant must be revalidated immediately before dispatch.
- Unknown or secret-bearing arguments that cannot be safely summarized are denied; do not hide values and then imply the operator reviewed them.

## Failure and attack cases

- Bootstrap challenge replay, expiry, brute force or parallel redemption: rate-limit and atomically consume; only one redemption succeeds.
- Local process attempts login/approval without operator credentials: reject and record a privacy-safe security event.
- Cross-origin form, forged Origin, hostile Host, CSRF omission or session fixation: reject before state change.
- Cookie theft/replay: short idle/absolute expiry, rotation and revocation; require HTTPS for non-loopback deployment (which remains unsupported here).
- Concurrent approval decisions: exactly one state transition succeeds.
- Database unavailable or migration fails: protected actions fail closed; do not silently run without session validation.
- Process restart: sessions and revocations remain consistent; expired sessions are rejected.
- Secret in exception, URL, cookie or audit payload: redact before logging; tests assert no raw value persists.
- Malicious MCP metadata: escape on render and treat as untrusted text; it cannot alter identity, grant or risk.

## Acceptance tests required before exposing the inbox

1. Bootstrap requires TTY and valid single-use challenge; replay and expired challenge fail.
2. Password hash is Argon2id; neither password nor challenge appears in database/logs.
3. Login rotates session; logout/reset revoke; idle and absolute expiry are enforced.
4. Session ID is not readable by JavaScript and is not stored in localStorage.
5. Missing/invalid CSRF, mismatched Origin/Host, hostile Host and cross-site requests cannot mutate state.
6. Unauthenticated local process cannot list, approve, reject or invoke.
7. Concurrent reviewers produce exactly one successful decision.
8. Restart preserves revocation and pending-review state; database failure fails closed.
9. Secret-bearing summaries are rejected or safely redacted before persistence; browser renders untrusted text as text.
10. Existing read-only configuration APIs remain separate from approval and invocation routes.

## Rollout

Implement authentication primitives and tests first; protect a harmless operator-session diagnostic route next; add a read-only approval inbox only after durable redacted review records exist; add decision endpoints last. Keep all approval and invocation endpoints absent/disabled until the entire ADR-0005/0006 gate passes. No hosted CI is required.
