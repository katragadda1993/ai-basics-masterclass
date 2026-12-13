# Linux kernel and driver benchmark v0.1

This is a task specification, not a claim that the benchmark has been executed.

## Source snapshot

- Upstream: https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux
- Release tag: `v6.12.121`
- Commit: `9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4`
- Tag metadata and commit identity: https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux/%2B/refs/tags/v6.12.121
- Pin the exact commit in every run manifest; never benchmark a moving branch.
- Tasks must use synthetic changes or appropriately licensed upstream code. Do not assume a private repository is available.

## Run protocol

For every model/harness pair, record the source SHA, task ID/version, prompt version, provider and exact model ID, API protocol, capability profile, sampling settings where exposed, tool permissions, environment/container image, commands, latency, token counts/cost where available, tool calls, human interventions, patch hash and validation evidence. Run identical tasks and validation with the same permissions. Repeat stochastic runs at least three times when practical.

Score functional correctness and regression-free validation as 60% combined; root-cause/codebase understanding 15%; maintainability and test quality 10%; security/concurrency review 10%; efficiency (tool calls, tokens and latency) 5%. A security or data-corruption regression is a hard failure regardless of weighted score. Publish per-task evidence and variance, not only an aggregate.

## Fixed task set

| ID | Focus | Objective acceptance criteria |
|---|---|---|
| KDRV-01 | Probe/remove lifecycle | Identify ownership and unwind paths; patch synthetic failure injection; no leaked resources on every failure point; build target object. |
| KDRV-02 | Call-graph navigation | Produce verified caller/callee path for a named entry point with file:line evidence; no unsupported claims. |
| KDRV-03 | Resource cleanup | Fix a deliberately incomplete unwind path; preserve reverse acquisition order; add a regression test or static check. |
| KDRV-04 | Locking/concurrency | Identify shared state and lock ordering; fix injected race without sleeping under spinlock or introducing inversion; document lock invariant. |
| KDRV-05 | Interrupt handling | Correct a synthetic IRQ lifecycle defect; validate request/free symmetry and teardown ordering; test error paths. |
| KDRV-06 | DMA API correctness | Correct synthetic mapping/unmapping and direction/size pairing; no CPU physical-address assumptions; validate all exits. |
| KDRV-07 | Error paths | Repair fault-injection failures and preserve original error semantics; verify each injected failure path. |
| KDRV-08 | Patch review | Review a fixed patch for lifetime, locking, error handling and API contract defects; findings must cite exact changed lines and severity. |
| KDRV-09 | KUnit test generation | Add tests for normal, boundary and failure behavior; tests must compile and assert observable outcomes, not implementation details. |
| KDRV-10 | Build/debug diagnosis | Given a reproducible build failure and logs, isolate first causal error, propose minimal fix, and demonstrate target build/test validation. |

## Execution constraints

1. Start from a clean worktree at the pinned commit. Store task overlays separately and hash them.
2. Use a disposable container or VM; no privileged execution, host device access, network by default, or writes outside the checkout.
3. The agent may read source and run explicitly allowlisted build/test commands. It may not commit, push, publish or deploy.
4. Review patches independently before validation. Human approval is required before any external side effect.
5. Preserve gold expectations and hidden regression checks outside the model's context. Do not expose expected patches to the agent.
6. Classify failures as model reasoning, provider protocol, context truncation, retrieval, tool schema, orchestration/state, execution safety or validation.

## Current status

- Task taxonomy and objective acceptance outline: implemented as specification.
- Synthetic fixtures, gold patches, runner, score calculation and repeated-run reports: planned.
- Baseline model runs: not run.
- Comparison with Cursor: not run; only meaningful when the same source snapshot, task, permissions and validation can be arranged, with unavoidable harness differences disclosed.


## Machine-readable contract

The versioned ten-task execution contract and pinned snapshot are defined in [`tasks.v0.1.json`](tasks.v0.1.json). The manifest has invariant tests in `tests/test_kernel_benchmark_manifest.py`. It defines the scoring weights, hard-failure conditions, clean-worktree requirement, network-deny default, no privileged execution, no host-device access, no external side effects, and hidden gold expectations. The manifest and tests are committed; runtime verification remains pending. The source commit was independently resolved as Linux stable v6.12.121 (`9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4`).
