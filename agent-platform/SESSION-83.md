# Session 83 — Atomic MCP catalog authorization snapshot

Date: 2027-01-02

## Repository inspection

Inspected `agent-platform/SESSION-82.md`, the current `agent_platform/mcp/secure_dispatch.py`, `agent_platform/mcp/catalog.py`, the existing dispatch tests, and the project dependency pins. The production dependency remains `mcp==1.30.1`; the v2 SDK experiment remains separate. The repository already provides `CatalogCache.snapshot(server_id, tool_name)`, which returns a detached tool definition and policy fingerprint while holding the catalog lock.

## Shipped change

Changed `agent_platform/mcp/secure_dispatch.py` so `dispatch_catalog_tool` obtains the policy fingerprint and tool definition from one atomic `snapshot()`, then validates arguments against that detached tool definition.

Previously, dispatch separately called `find()`, `validate_arguments()`, and `fingerprint()`. A concurrent catalog refresh could therefore pair a tool risk/schema from one catalog generation with a fingerprint from another. This is a time-of-check/time-of-use authorization risk: an approval could be checked against a policy different from the policy that supplied the tool risk and schema.

New regression coverage in `tests/test_mcp_catalog_dispatch_snapshot.py` verifies:
- dispatch does not use the separately locked `find`, `validate_arguments`, or `fingerprint` accessors;
- valid read-only arguments reach the invocation;
- additional arguments rejected by the schema fail closed and never invoke the tool.

## Design choice

Alternatives considered:
1. Keep the three separate catalog reads — rejected because the reads are not an atomic policy snapshot.
2. Hold the catalog lock across schema validation, approval consumption, and remote invocation — rejected because a slow remote tool would block discovery/catalog refresh and create lock contention.
3. Capture a detached definition plus fingerprint atomically, validate the detached definition, then pass that fingerprint into the existing approval gate — selected. A catalog change after the snapshot still causes a stale approval fingerprint to fail closed at approval consumption. Read-only calls use the captured schema/risk snapshot for that dispatch.

The remaining interval between snapshot and remote invocation is intentional: write approvals are bound to the snapshot fingerprint, and the authenticated approval store rejects a ticket minted against another fingerprint. No automatic replay is introduced for ambiguous transport failures.

## Verification

- Repository inspection: completed.
- Source update accepted by GitHub: commit `8e4839903d2d7a993da110e71508a4ded918385c`.
- Regression test file created: commit `8b50e8b488fd98b02fba78e096032b02f773be7d`.
- Assertion tightened to the public fail-closed exception: commit `b79b03c90909b2c0cd7c21ad86567ded03364fcf`.
- GitHub read-back of implementation and test: completed; confirmed source SHA `cc4594597c72140f59805216b76c65ce5b2c7fbe` and test SHA `b568e09fd41560698ccccabf61f504a8fda214f6`.
- Local pytest, Ruff, mypy, dependency audit, and smoke tests: not run; this session had repository connector access but no local Python execution environment. No test pass count is claimed.
- No hosted CI was added.

Run locally:

```bash
cd agent-platform
uv sync --extra dev
uv run pytest -q tests/test_mcp_catalog_dispatch_snapshot.py tests/test_secure_dispatch.py
uv run ruff check agent_platform/mcp/secure_dispatch.py tests/test_mcp_catalog_dispatch_snapshot.py
```

## Current MCP SDK check

Checked the official MCP Python SDK release page on 2027-01-02. The latest stable v2 release shown is v2.4.1, published 2026-12-21. Official documentation describes v2 as the current stable line, Python 3.11+, with stdio, Streamable HTTP and SSE support and protocol revision 2026-07-28. Production remains pinned to v1.30.1; no SDK migration was attempted.

- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/
- https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/get-started/installation.md

## Remaining risks and benchmark impact

- Regression tests are authored and read back, but not executed in this session.
- A snapshot ensures coherent catalog policy at the point of dispatch; it does not make a remote server trustworthy. Server outputs remain untrusted and require result validation.
- Approval is one-time and policy-bound. Ambiguous transport failures must not trigger automatic replay of a potentially completed external side effect.
- No real GitHub MCP server credentials are configured by these tests.
- General coding benchmark and Linux kernel/driver benchmark results are unchanged.
- No production readiness claim.

## Next milestone

Run the focused MCP dispatch suite in a clean Python 3.11+ checkout. Then add a deterministic concurrent catalog-refresh test around the snapshot boundary and continue the production approval/result-validation integration. Preserve the isolated v2 experiment and do not migrate the production SDK until compatibility tests justify it.
