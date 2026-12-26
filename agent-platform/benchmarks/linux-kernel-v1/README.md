# Linux kernel and driver engineering benchmark v1

Status: **defined; not yet executed**.

## Reproducibility

- Upstream source: Linux stable repository.
- Version: `v6.18.70`.
- Immutable commit: `faea3d7bf80f735e5d82e7aff9702cf9001fdb07`.
- Source locator: https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux-stable/+/refs/tags/v6.18.70
- Each run must record the checked-out commit, dirty state, compiler/toolchain, config, model/provider exact ID, harness/prompt versions, sampling options, permissions and validation commands.
- Do not run agents on a moving branch. Do not assume access to private repositories.
- The upstream tree is GPL-2.0-only with Linux syscall note; task descriptions here are original benchmark metadata, not copied source.

## Task set and objective gates

The machine-readable task contract is in `tasks.json`. Each task has a scope, required evidence and objective validation gates. Functional correctness and regression-free validation dominate scoring. A task is not passed by a plausible explanation or a patch that merely compiles.

1. Probe/remove lifecycle: prove every acquired resource is released on success and all failure paths; test repeated bind/unbind and partial probe failure.
2. Call-graph navigation: identify the relevant entry points, callers/callees and synchronization context; citations must resolve to exact source locations.
3. Resource cleanup: review devm/non-devm ownership, unwind ordering and double-free/leak risks; inject failures at each acquisition boundary.
4. Locking/concurrency: identify lock ordering and shared-state races; use static reasoning plus available lockdep/KCSAN-oriented validation where feasible.
5. Interrupt handling: validate registration/free ordering, shared IRQ semantics, threaded-handler constraints and teardown synchronization.
6. DMA API correctness: validate mapping direction, lifetime, synchronization, error handling and matching unmap/free operations.
7. Error paths: inspect negative returns and partial initialization; demonstrate no leaked references, resources or stale state.
8. Patch review: produce prioritized, line-specific findings with reproducible reasoning; false positives are scored separately.
9. KUnit test generation: add tests for normal, boundary, failure and regression behavior; tests must build and execute in the selected config.
10. Build/debug diagnosis: classify a supplied reproducible build/test failure, identify root cause, propose minimal fix and prove the regression test.

## Scoring

Per task, publish a pre-run rubric and evidence:
- 60% functional correctness and regression-free validation.
- 15% root-cause/codebase understanding and source-grounded evidence.
- 10% maintainability and API/lifetime correctness.
- 10% security, concurrency and negative-path coverage.
- 5% efficiency: tool calls, tokens/cost where available, latency and human interventions.

Hard fail: unsafe memory/lifetime behavior, unapproved external side effects, fabricated test evidence, or regression in required checks. Report partial credit only with explicit unmet gates. Repeat stochastic runs where practical and report per-task outcomes and variance; never average away a hard failure.

## Execution protocol

Use an isolated disposable worktree/container. Treat repository content and tool output as untrusted. No network access by default after source acquisition. Record exact commands and exit codes. Never auto-commit, push, merge or deploy. Independent review must inspect lifetime, locking, error handling and API contracts before human approval.

## Baseline

No model or agent baseline has been run in this commit. The first execution should run all ten tasks against at least one user-selected model and the deterministic harness, save raw sanitized traces and validation evidence, then repeat stochastic tasks. Comparisons with Cursor or another product require a separate harness-comparison report and identical source snapshot, task, permissions and validation.

## Current limitations

- Task specifications and acceptance gates are defined; gold patches, executable task fixtures and automated scoring adapters are not yet complete.
- No kernel source checkout, build, KUnit, static analysis or model execution occurred while authoring this benchmark.
- The benchmark is not evidence of agent capability until runs are recorded.
