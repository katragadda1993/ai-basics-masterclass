# Session 67 — Ambiguous external write outcomes

Date: 2026-12-26

## Shipped
- agent_platform/mcp/secure_dispatch.py: require a durable dispatch_started audit record after one-time approval consumption and before invoking write/consequential tools.
- Exceptions and cancellation after a write invocation begins are recorded as outcome_unknown, not as definite failure. Read-only cancellation remains cancelled.
- Added regression tests for a timeout after request transmission and cancellation while a remote write is in flight.
- Updated the implementation matrix with behavior and limitations.

## Verification
- GitHub source/test/matrix writes completed and source/test files were fetched back successfully.
- Runtime tests, Ruff, mypy, Docker smoke tests, and live MCP integration were not run; this environment provides repository connector access but no checkout/runtime.
- No hosted CI was added.

## Security and recovery rationale
A timeout or cancellation after sending a remote write cannot prove that the remote service did not commit it. Marking it failed encourages unsafe blind retries. The host now records an uncertain outcome. Automatic retries remain disabled unless an adapter supplies an idempotency key or a read-after-write reconciliation procedure.

## Alternatives considered
1. Treat every exception as failure: rejected because it can duplicate side effects on retry.
2. Treat every exception as success: rejected because it can hide lost writes.
3. Record outcome_unknown and require reconciliation: selected as the conservative transport-neutral behavior.

## Remaining risks
- The audit sink must actually be durable; callback wiring and transactional guarantees need runtime integration tests.
- A process crash between intent recording and invocation leaves an ambiguous state by design.
- Remote adapters need per-tool idempotency/reconciliation support.
- Existing test suite remains unexecuted in this environment.

## Next milestone
Implement a durable dispatch journal with explicit prepared/started/completed/unknown states, correlation IDs, restart recovery, and no automatic replay of unknown writes.
