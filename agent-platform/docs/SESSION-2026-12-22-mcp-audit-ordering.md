# Session: MCP approval audit ordering — 2026-12-22

## Shipped

- Split consequential tool audit into `write_intent` and `write_authorized`.
- Persist intent before approval consumption.
- Emit authorization only after the exact single-use approval is consumed.
- Fail closed if either required audit write fails.
- Re-check catalog fingerprint, risk, schema and validated arguments after each awaited audit boundary.
- Added regressions for invalid/tampered approval and authorization-audit persistence failure.
- Updated the product security invariant.

## Why

Previously, `write_authorized` was persisted before the approval ticket was checked and consumed. An invalid ticket could therefore leave an audit record that falsely implied authorization. The new event sequence gives intent and authorization distinct meanings.

## Verification

- GitHub repository files were updated and read back successfully.
- Python tests, formatting, typing, security scans and live MCP interoperability were not run in this connector environment.
- Local command: `cd agent-platform && pytest -q tests/test_mcp_invocation.py`.

## Remaining risks

- Approval tickets are deliberately consumed if the authorization audit write fails after consumption; this avoids replay but may require a fresh human approval.
- External side effects can still have an unknown outcome after timeout/disconnect; automatic retries remain unsafe.
- The authenticated approval UI and durable application-level audit composition are not complete.
- MCP stateless HTTP 2026-07-28 remains an experimental partial transport.

## Next milestone

Complete an authenticated approval inbox and integration tests across the mock local MCP server and official GitHub MCP server, with no GitHub credentials assumed or configured by this change.
