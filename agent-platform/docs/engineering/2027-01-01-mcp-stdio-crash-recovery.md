# Engineering run — 2027-01-01: MCP stdio crash recovery

## Change shipped

Added `test_abrupt_child_exit_is_observed_and_fresh_client_recovers` to
`experiments/mcp-sdk-v2/test_stdio_transport.py`.

The fixture now exposes a `crash_process` tool that exits its child process
without returning an MCP response. The test requires the host to observe a
transport failure (or an MCP error result) within a bounded deadline, then
launches a new client and confirms a separate read call succeeds.

This intentionally does not retry the interrupted call. A crashed child may
have performed an external side effect before dying, so replay would risk
duplicating an operation whose outcome is unknown.

## Verification

- GitHub source read before change: passed.
- GitHub update operation: passed.
- GitHub read-back of the complete changed test file: passed; returned blob SHA
  `ea0e492b2e23546b2de08fcb6a1eb81673070410`.
- Commit: `e49e9f3ed7df0056e86c0411e66974e38dabbc63`.
- Runtime pytest: not run; this repository connector does not expose a local
  Python checkout/runtime.
- Ruff, mypy, full security suite and Docker smoke tests: not run.

## Current dependency decision

The official MCP Python SDK release page was checked on 2027-01-01. The newest
release shown is v2.4.1, published 2026-12-21. The production package still
pins `mcp==1.30.1`; the v2 subprocess experiment is isolated from that
production dependency. Do not migrate the production adapter until the
transport, authorization, OAuth, pagination, cancellation and compatibility
tests execute successfully.

Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/

## Alternatives considered

1. Automatically restart and replay the failed MCP call — rejected because
   the remote side-effect outcome can be unknown.
2. Mark the whole registry permanently failed — rejected because unrelated
   servers should remain usable.
3. Surface the failed request as indeterminate, preserve the audit trail, and
   recover with a fresh transport without replay — selected for this test.

## Remaining risks

- The test's actual behavior against SDK v2.4.1 remains unverified.
- The fixture's abrupt process exit may be represented as an SDK timeout,
  transport exception or MCP error; the test accepts transport exceptions and
  error results but must be run to confirm the SDK behavior.
- Registry-level reconnection/backoff and operator-visible indeterminate
  outcome handling are not implemented by this test.

## Benchmark impact

No general coding or Linux kernel benchmark was run. No success-rate, latency,
token or cost improvement is claimed.

## Next milestone

Run the isolated SDK v2 transport tests in a real Python 3.11+ checkout, then
add registry-level crash-state tests proving that a failed write is never
automatically replayed and that unrelated MCP servers remain available.
