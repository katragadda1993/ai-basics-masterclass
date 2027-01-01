# Engineering run — 2027-01-02: bounded MCP reconnect attempts

## Finding
The MCP registry's reconnect method validated that max_attempts was at least one, but had no upper bound. A caller could request an arbitrarily large retry loop. Exponential backoff was capped, but the number of attempts was not.

## Change
- Bound max_attempts to the inclusive range 1..10.
- Reject booleans and non-integers as before.
- Added a regression test that establishes a live connection, requests 1,000,000,000 attempts, and verifies rejection occurs without disconnecting or changing the live connection.

## Verification
- GitHub source read-back: passed for registry implementation and regression test.
- Python/pytest execution: not available through the connected repository workflow; not run.
- Ruff, mypy, security scan, Docker smoke test: not run.
- No benchmark was run; no benchmark improvement is claimed.

## Design note
Three options were considered: leave the caller fully in control, cap attempts at a moderate fixed ceiling, or require a deadline-only retry budget. A hard cap of 10 is selected for this current API because it is a minimal backwards-compatible guard; a future deadline budget can be layered on without permitting unbounded loops.

## Remaining risks
The cap does not itself impose a total wall-clock deadline, and retryability still depends on the caller's exception classification. MCP tool calls are not replayed by this reconnect method. Runtime verification remains outstanding.
