# Session 72 — capability probe concurrency regression

Date: 2026-12-27

## Repository inspection

Inspected the product README, pinned dependency metadata, capability probe implementation, capability-probe tests, provider contract tests, and MCP invocation tests. The capability runner validates probe metadata before provider callbacks, bounds concurrency with a semaphore, converts timeouts/errors/ambiguous returns to UNKNOWN, sorts probe keys, and propagates cancellation.

The gap addressed was direct regression coverage for the concurrency ceiling and child-task cleanup under cancellation.

## Shipped artifact

Added tests/test_capability_probe_concurrency.py with two tests:

1. Four independent probes run with a configured concurrency limit of two; the test asserts peak concurrency is exactly two, every probe completes, and observation order is deterministic.
2. Parent cancellation propagates and the in-flight probe's finally cleanup runs before cancellation returns.

Test commit: 65a56cb46d0a55b67b1b90ddb4c8be715aeb54ba.

Updated agent-platform/README.md with the regression-test command and current MCP SDK compatibility decision. README commit: 59f7fa797ed36e23b98b684f49279eade4d9fad3.

## Current public compatibility finding

The official Python MCP SDK release page lists v2.4.1, published 2026-12-21, as the latest v2 release. SDK v2 is the stable line and supports the 2026-07-28 protocol revision while serving earlier protocol clients; v1 is maintenance-only. The product currently pins mcp==1.30.1.

Decision: retain the v1 pin until the full local security and transport suite can run against a v2 adapter. An immediate dependency bump risks breaking approval, cancellation, redirect, and transport behavior without evidence.

Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/

## Verification

- Repository/source inspection: passed.
- New test file committed: passed.
- README update committed: passed.
- Python/pytest execution: unavailable through the GitHub connector; not run.
- Ruff, mypy, dependency audit, clean install and application smoke tests: not run.
- No automated pass count is claimed.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_capability_probe.py tests/test_capability_probe_concurrency.py
```

## Design alternatives and failure review

- A fixed worker pool also bounds concurrency but adds queue machinery; the existing semaphore is simpler.
- Serial probes simplify cancellation but increase latency; bounded concurrency is retained.
- Unbounded gather lowers wall-clock time but can overload provider endpoints; rejected.

Cancellation is verified at the orchestration boundary. A callback that suppresses cancellation can still delay shutdown; adapter-level deadlines remain necessary. Probe results are capability evidence, not authorization: every tool call must still pass the independent MCP grant/schema/approval/audit boundary.

## Remaining risks

- New tests have not been executed locally.
- The package remains on MCP SDK v1 maintenance line.
- No real provider was probed in this session.
- Full product installation/deployment, browser UI, task engine, and VS Code extension remain incomplete as previously documented.

## Next milestone

Build an isolated MCP SDK v2 compatibility adapter and contract tests for tool discovery, schema preservation, cancellation, redirect handling, and error mapping. Run the complete suite locally before changing the production dependency pin.

No curriculum files, prototype files, hosted CI, or automation settings were changed.