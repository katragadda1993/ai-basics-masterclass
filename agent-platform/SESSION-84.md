# Session 84 — Revalidate MCP catalog policy at invocation boundary

Date: 2027-01-02

## Repository inspection

Inspected the current main-branch repository metadata, Session 83 report, production MCP dispatch implementation, catalog cache, approval tests, and project dependency pins. The prior session established an atomic catalog snapshot, but inspection exposed a remaining deterministic interleaving: a catalog refresh could occur after the snapshot and before the remote invocation. The approval ticket was consumed against the captured fingerprint, but dispatch did not re-check that the fingerprint was still current immediately before invoking the tool.

## Shipped change

Updated `agent-platform/agent_platform/mcp/secure_dispatch.py`:

- Added an optional trusted `policy_is_current` guard to the common dispatch function.
- Catalog dispatch supplies a guard that captures a fresh atomic snapshot and compares its fingerprint with the fingerprint used for schema validation and approval.
- The guard runs after grant/approval handling and immediately before tool invocation.
- A catalog change during validation or approval handling therefore fails closed and does not invoke the remote tool.

Added `test_catalog_refresh_after_snapshot_denies_before_write_invocation` to `agent-platform/tests/test_mcp_catalog_dispatch_snapshot.py`. The test injects a catalog refresh between the initial snapshot and the final policy check, and verifies that the write is denied and the invocation callback is never called.

## Design alternatives considered

1. Hold the catalog lock across the remote invocation — rejected because slow or hung MCP servers would block discovery and catalog refresh.
2. Rely only on the initial atomic snapshot — rejected because a refresh can occur between snapshot capture and invocation.
3. Capture one atomic snapshot, validate/approve against it, then re-check its fingerprint immediately before invocation — selected as a bounded fail-closed improvement without holding a lock across network I/O.

The final re-check narrows the race window but cannot provide a transaction with a remote MCP server. A server can still change behavior independently after discovery. Consequential actions must continue to rely on exact user approval, operator grants, trusted server configuration, and server-side safeguards. No automatic replay is introduced.

## Verification

- Repository inspection: completed.
- Source update accepted by GitHub: `4ec7b2f8132e798c724e40ee10b40080c1fa0020`.
- Regression test update accepted by GitHub: `3f1de0adf1a43e64dd2fa6529403871cd89411e6`.
- Post-commit read-back: pending.
- Local pytest, Ruff, mypy, dependency audit and smoke tests: not run; this session had GitHub connector access but no local Python execution environment. No test pass count is claimed.
- No hosted CI was added.
- No GitHub MCP credentials or live external server were configured.

## Commands to run in a clean checkout

```bash
cd agent-platform
uv sync --extra dev
uv run pytest -q tests/test_mcp_catalog_dispatch_snapshot.py tests/test_secure_dispatch.py
uv run ruff check agent_platform/mcp/secure_dispatch.py tests/test_mcp_catalog_dispatch_snapshot.py
```

## Current public MCP SDK check

Checked the official MCP Python SDK release page on 2027-01-02. The latest stable v2 release listed is v2.4.1, published 2026-12-21. Official v2 docs describe Python 3.11+, stdio, Streamable HTTP and SSE, and protocol revision 2026-07-28. Production remains pinned to v1.30.1; migration is not part of this change.

- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/
- https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/get-started/installation.md

## Remaining risks and benchmark impact

- The new regression test is committed but not executed in this connector-only session.
- The final policy check is not a distributed transaction with the MCP server; the server remains an untrusted remote actor.
- A failed/ambiguous transport call must not be retried automatically because the remote side effect may already have completed.
- General coding and Linux kernel/driver benchmark results are unchanged; this change improves a security invariant but does not establish model quality or task-success uplift.
- No production-readiness claim.

## Next milestone

Run the focused MCP dispatch tests and static checks in a clean Python 3.11+ checkout. Then continue MCP result-shape/output validation and multi-server acceptance coverage (including a mock GitHub-compatible server and local test server). Preserve the SDK v2 experiment separately until production compatibility tests justify migration.
