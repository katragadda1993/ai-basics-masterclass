# Session 74 — fixed Linux kernel/driver benchmark specification

Date: 2026-12-27

## Repository inspection

Read back the current product README, pyproject dependency pins, and Session 73 report. The product is still an early MCP security-core implementation; the SDK v1 dependency pin remains `mcp==1.30.1`. No assumption was made that the prior session's tests had run.

## Shipped artifact

Added a versioned ten-task Linux kernel/driver benchmark specification under the required standalone product folder:

- `benchmarks/linux-kernel-driver/v1/tasks.json`
- `benchmarks/linux-kernel-driver/README.md`

Tasks cover probe/remove lifecycle, call-graph navigation, resource cleanup, locking/concurrency, interrupt handling, DMA API correctness, error paths, patch review, KUnit generation, and build/debug diagnosis. The manifest fixes acceptance criteria, a failure taxonomy, execution constraints, repeat count and scoring weights before any model is evaluated.

Commits:
- Manifest: `de58103c18dfb1d02b8bd623ad410e9629a3f0b1`
- Protocol README: `523c33b0274225e2b058a220c0ebec928a736c32`

Both files were fetched back from GitHub after creation. Their current blob SHAs are:
- README: `c4772771bdca035da2374d0aa20022a552223964`
- tasks.json: `49aafb94402bdba210f23dc45f4fae9d2ab30087`

## Baseline selection

Pinned upstream stable Linux 6.18.71 at commit `68322516d3972657bbf338e17fd1dcad276aa2ad`, dated 2026-12-23. The moving branch name is recorded for provenance only; all benchmark runs must use the immutable commit and verify checkout SHA.

## Current MCP SDK finding

The official Python MCP SDK release page now lists v2.4.1, released 2026-12-21. v2 is the stable line; it speaks protocol revision 2026-07-28 and retains compatibility with earlier protocol clients. v1 is maintenance-only. v2.4.1 includes bounded JSON decoding and logging bounds. This strengthens the case for a dedicated migration spike, but does not justify changing the product's pin without running its security-sensitive tests.

Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/
- https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/whats-new.md

## Design alternatives

1. Benchmark a moving stable branch: rejected because results would not be reproducible.
2. Pin an immutable stable commit: selected; provides a reviewable source snapshot.
3. Benchmark synthetic fixtures alone: rejected as insufficient evidence of real repository navigation/build behavior. Synthetic fixtures remain useful for deterministic fault injection.

## Verification

- Repository and previous-session inspection: completed.
- Two files created and read back from GitHub: passed.
- JSON parser / schema validation: not run (no local Python runtime exposed by GitHub connector).
- Pytest / Ruff / mypy: not run.
- Kernel checkout/build or task validators: not run.
- No model benchmark scores or pass rates claimed.

## Remaining risks

- This is a task contract, not executable fixture implementation or a benchmark runner.
- Objective task validators and fixture snapshots still need to be added.
- SDK v2 migration remains unimplemented; the existing v1 behavior must be preserved until the local full test suite and security regressions pass.
- Product web UI, task engine, Docker sandbox, native execution and VS Code extension remain incomplete.

## Next milestone

Build a deterministic benchmark runner and fixture harness for a subset of tasks, then complete the dedicated MCP SDK v2 adapter compatibility spike without replacing the current v1 path. Run local contract/security tests before making any migration decision.
