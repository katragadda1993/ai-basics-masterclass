# Engineering session — 2026-12-27

## Shipped

Closed an MCP authorization time-of-check/time-of-use gap. A write approval could be consumed and an authorization audit written, then the operator's grant could be revoked while the audit sink was awaited. The dispatcher previously proceeded based on the earlier grant check.

The invocation gate now revalidates the exact operator/server/tool/risk grant after asynchronous audit operations and immediately before resolving the transport. If revoked, dispatch is denied, a denial audit is attempted, and the consumed one-time approval cannot be replayed.

## Alternatives considered

1. Trust the grant snapshot captured before the first await — rejected because grants can be revoked during audit I/O.
2. Re-check only when preparing the approval ticket — rejected because approval can remain pending while an operator's grant changes.
3. Re-check immediately before dispatch after awaited authorization operations — selected as the narrowest fail-closed fix.

## Security and recovery behavior

- No transport call occurs after grant revocation.
- The already-consumed ticket is not restored, avoiding replay races.
- If the denial audit sink fails, the request still fails closed; the audit outage remains an operational alert.
- A remote side effect is not dispatched by this path when the grant check returns false.

## Changed paths

- `agent-platform/agent_platform/mcp/invocation.py`
- `agent-platform/tests/test_mcp_grant_revocation.py`
- `agent-platform/IMPLEMENTATION-MATRIX.md`

## Commits

- Implementation: `6a365a27031738492683e6d52fa5f05972689ab2`
- Regression: `b459a20e9fc9217ca8629a1e56b0f40a19bfcb72`
- Matrix: `30ef37833b8be9fb0c9fb3ea9094e13ff24d1391`

## Verification

GitHub file updates succeeded. Source and regression artifacts are committed. This connector does not expose a checked-out Python runtime; pytest, Ruff, mypy, package install, and live MCP integration tests were not run. No pass count is claimed.

Suggested local verification:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_grant_revocation.py tests/test_mcp_invocation.py
ruff check agent_platform tests
mypy agent_platform
```

## Benchmark impact

No model, general coding, or Linux kernel benchmark was run. No task-success, token, latency, or cost improvement is claimed.

## Remaining risks

- Grant-store consistency across multiple workers/processes depends on the injected grant checker and its backing store.
- A grant may be revoked after the final synchronous check but before or during the external request; preventing that requires an atomic authorization lease or transport-side fencing, not merely another local check.
- Durable audit storage and full transport acceptance tests remain incomplete.
- The product remains experimental and is not production-ready.

## Next milestone

Introduce an authorization lease/version (or transactionally held grant snapshot) that the dispatch layer can validate at the final side-effect boundary; then run the MCP approval, cancellation, timeout, reconnect, and duplicate-dispatch acceptance tests in a real local checkout.

No hosted CI was added. Curriculum and `workflow-platform/` prototype remain untouched.
