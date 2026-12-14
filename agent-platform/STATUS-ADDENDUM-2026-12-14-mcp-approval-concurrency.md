# Product status addendum — 2026-12-14 (MCP approval replay regression coverage)

## Shipped

Added `tests/test_mcp_approval_concurrency.py` under the standalone `agent-platform/` product folder.

The new async regression cases cover:
- Two concurrent invocations attempting to consume one already-approved ticket: at most one transport dispatch is permitted.
- Reusing a ticket with modified arguments: the invocation remains approval-gated and no transport call occurs.
- A write-risk grant without the corresponding local write permission: denied before dispatch.

The tests use an in-memory catalog and a blocking fake transport. They require no external MCP server or credentials and do not perform external side effects.

Commit: `5a8177434a3fb55bb2df31b48a1d18a4b8196897`.

## Verification truth

The GitHub contents API accepted the test file commit. This environment has no local checkout or Python runtime attached to the repository, so the new tests were **not executed**. Ruff, mypy, the full pytest suite, dependency/security scans and application smoke checks were also **not run**. No test pass, deployment readiness, or release readiness is claimed. No hosted CI was added.

## Design alternatives considered

1. Reusable approval token — rejected: it permits replay and duplicate external writes.
2. Per-request ticket consumed atomically before dispatch — retained: the current host removes/consumes the ticket before transport invocation, and the test verifies concurrent replay does not dispatch twice.
3. Idempotency key delegated to the remote MCP server — useful defense in depth but not guaranteed by MCP tools or third-party servers; it cannot replace local single-use approval.

The trade-off is deliberate: if a remote write times out after it may have committed, the ticket remains consumed. The platform must not automatically retry; the operator must inspect remote state and explicitly authorize a new invocation.

## Adversarial/failure analysis

The test suite targets ticket replay, argument substitution and under-granted writes. Remaining cases include process-crash boundaries around durable ticket consumption, concurrent catalog refresh, transport timeout after remote commit, store corruption, and authenticated identity/audit for human approval. The in-memory host ledger is process-local and is not a substitute for durable cross-process approval storage. The HTTP approval-decision surface remains intentionally unavailable until authenticated operator identity, CSRF protection and durable audit are complete.

## Benchmark impact

No model benchmark score changes. These tests strengthen the safety precondition for any future tool-using coding benchmark by reducing the chance that concurrent orchestration duplicates a side effect. They do not establish model accuracy or tool-call efficiency.

## Current quality gate

Not run in this session. Run locally from a clean checkout:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_approval_concurrency.py tests/test_mcp_approval_binding.py tests/test_mcp_approval_store.py
ruff check src tests
mypy src
```

Then run the repository's documented full quality gate and app smoke checks before merging/releasing.

## Status

| Capability | State |
|---|---|
| Exact-argument approval binding | Implemented; regression tests added, execution unverified |
| Catalog fingerprint binding | Implemented; regression tests exist, execution unverified |
| Single-use concurrent ticket consumption | Implemented in host; new regression test added, execution unverified |
| Authenticated human approval API | Planned; intentionally not exposed |
| Durable approval-store crash/recovery | Partial; process-local default remains unsuitable for multi-worker production |
| GitHub MCP server connection | Not configured; native GitHub connector access is not an MCP server connection |

## Next milestone

Execute the local test/lint/type gates, then close the authenticated approval decision boundary and durable multi-worker ticket lifecycle. Continue provider capability contract probes and the deterministic benchmark runner without changing the domain-neutral product scope.
