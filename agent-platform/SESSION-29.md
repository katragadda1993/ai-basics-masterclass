# Session 29 — Monotonic MCP progress validation

Date: 2026-12-18

## Shipped

Hardened request-scoped progress handling in the experimental MCP 2026-07-28 stateless Streamable HTTP adapter.

- Progress values must be finite numbers; booleans, NaN and infinities are rejected.
- Progress must strictly increase for the lifetime of the active request.
- Optional totals must be finite, positive and greater than or equal to the current progress.
- The opaque progressToken is removed before callback parameters are forwarded to application code, reducing accidental token disclosure in UI state and logs.
- Added regression coverage for decreasing progress, non-finite values, token stripping and correct SSE event delimiters.
- Updated the transport guide and implementation matrix.

The design compares rejecting out-of-order progress at the transport boundary, silently sorting/buffering events, and passing all notifications downstream for UI interpretation. Rejecting malformed or non-monotonic progress was chosen: buffering changes event timing and sorting can conceal a broken or malicious server; forwarding untrusted regressions creates confusing task progress. A failing callback aborts the request rather than silently accepting corrupt state.

## Changed paths

- agent-platform/agent_platform/mcp/stateless_http.py
- agent-platform/tests/test_mcp_stateless_progress.py
- agent-platform/docs/MCP_STATELESS_HTTP.md
- agent-platform/IMPLEMENTATION-MATRIX.md
- agent-platform/SESSION-29.md

## Verification

- Inspected current source, regression tests, docs, implementation matrix and previous session report through GitHub.
- Wrote changes through the connected GitHub repository integration.
- Read back source, test file and matrix after writes; confirmed finite-value validation, monotonic guard, token stripping and added tests are present.
- Local pytest, Ruff, Mypy, type checking, dependency/security scans and live MCP interoperability: NOT RUN. The current connector environment does not provide a repository execution environment.
- No GitHub credentials were configured for the product's MCP integration; the connected repository tool is separate from product MCP configuration.
- No hosted CI, PR, publish, deployment or external side-effect workflow was initiated.

## Commits

- 2353db4293a19d1b60090c711bf6c9b56636b04f — finite and monotonic progress validation; strip opaque token from callback.
- 6120bb87c6416c2364763ce77725cc3e9f42217a — monotonic/non-disclosure regression tests.
- 05c61dc2b25a10827bff728bba8c73484098d376 — align boolean-value assertion with stricter error.
- ad436b10df00d81d999b8dfc348d5a61c8c831fb — correct SSE fixture event delimiters.
- ecdc ab2ba5ed4b746f2518fc519a9f1563d12910 — transport documentation.
- 729abf94cb5c46aabe229c8215b7c1ca7c0a34af — implementation matrix.

## Quality gate

Repository read-back and source-level consistency checks only. Runtime test count: not run; pass/fail counts unavailable. No coding benchmark was run, so no benchmark score or task-success improvement is claimed.

## Remaining risks

- The adapter is still experimental and is not wired into the MCP registry lifecycle.
- No durable progress event store or web UI integration exists.
- Callback message text still needs application-level length limits and safe rendering before persistence/display.
- Progress tokens correlate a notification but do not authenticate the server.
- Full protocol negotiation, MRTR, subscriptions, OAuth, resource/prompt support and live interoperability remain incomplete.

## Next milestone

Wire the stateless HTTP adapter into registry lifecycle behind explicit protocol-version selection, then add concurrent-request isolation and cancellation/timeout integration tests. Preserve the approval gate as the mandatory boundary for every tool invocation.
