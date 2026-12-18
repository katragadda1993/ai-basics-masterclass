# Session 28 — MCP progress correlation hardening

Date: 2026-12-18

## Shipped

Hardened the experimental MCP 2026-07-28 stateless Streamable HTTP progress path. Every request now sends a unique `progressToken` in `params._meta`. The SSE reader invokes the async callback only for progress notifications echoing that exact token. Notifications with unrelated tokens are ignored. Matching progress values reject booleans/non-numeric values; optional totals must be positive and cannot be below the reported progress.

Added a regression case for an unrelated progress token and a negative test for boolean progress values. Updated the README, transport guide and implementation matrix.

## Changed paths

- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_stateless_progress.py`
- `agent-platform/docs/MCP_STATELESS_HTTP.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`
- `agent-platform/README.md`
- `agent-platform/SESSION-28.md`

## Design decision

Compared buffering, a process-global progress bus, and request-scoped token correlation. Kept request-scoped delivery: buffering delays UI feedback; a global bus risks cross-task leakage; token correlation matches the MCP progress model and preserves request isolation. The transport callback remains an application hook, not an authorization boundary.

## Verification

- Inspected current registry, connection protocol, transport, tests, README and matrix through GitHub.
- GitHub writes and read-back: succeeded.
- Local pytest, Ruff, Mypy and integration smoke tests: NOT RUN; no local repository execution is available in this run.
- No hosted CI, external credentials, PR, publish or deployment side effects.

Commits:
- `e54721c417bf23644d64bb4accd0cd220e319fc9` — request token and correlation check
- `16edf4e37c11c50127099c6de3011196a2d73605` — correlation regression test
- `ecdb7ef9d2a6017876c04e2f189a9cf48f346087` — transport guide
- `6c58f79de3fb28da177190eb78777ee8837fe422` — implementation matrix
- `eb3244c560e95a6a49b70972eabb350d226ff52e` — malformed progress regression test
- `737fc613fd4cea39ca6ef1d86a5442d874de962b` — README
- Session report commit follows.

## Quality gate

Repository read-back only. Automated runtime checks are pending. No coding benchmark task was run; no benchmark score or task-success improvement is claimed.

## Remaining risks

- Progress notifications are not persisted as durable task events or surfaced in the web UI.
- Stateless HTTP remains separate from registry lifecycle integration.
- Progress message content is untrusted server output and must be bounded/redacted by the application before persistence or display.
- Strictly increasing progress enforcement and explicit rate limiting remain follow-up work.
- Full MCP protocol negotiation, MRTR, subscriptions, OAuth and live interoperability remain incomplete.

## Next milestone

Add monotonic progress tracking per active token, then wire stateless HTTP into the registry behind explicit protocol selection and add concurrent-request tests proving no cross-task progress leakage. Execute the full local quality gate when a local checkout is available.
