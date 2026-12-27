# Linux kernel and driver benchmark v1

**Status: specification only; not executed.** The task manifest defines ten fixed task contracts. It is not a claim that an agent has passed them or that the fixtures already exist.

## Immutable source snapshot

- Upstream: https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git
- Ref at selection: `linux-6.18.y`
- Version: `6.18.71`
- Commit: `68322516d3972657bbf338e17fd1dcad276aa2ad`
- Commit date: 2026-12-23

Every run must check out the immutable commit, not the moving branch. Record the actual checkout SHA and fail setup if it differs. The benchmark tasks should use small synthetic fixtures and appropriately licensed excerpts; do not assume access to a private kernel tree.

## Task set

See [tasks.json](v1/tasks.json). It covers probe/remove lifecycle, call-graph navigation, resource cleanup, locking/concurrency, interrupt handling, DMA API correctness, error paths, patch review, KUnit test generation, and build/debug diagnosis.

## Reproducibility protocol

1. Create a fresh disposable worktree at the pinned source commit for each run.
2. Use identical task text, fixture revision, tool grants, timeout, validation commands and environment for every model/harness.
3. Record model/provider/version, harness and prompt/config versions, sampling settings, source SHA, tool calls, human interventions, wall time, token counts and cost when available.
4. Run each task three times where stochastic generation is involved. Keep all attempts; do not select the best run.
5. Run validators from a clean state. A task cannot pass on a claimed test result: preserve command, exit code and bounded output.
6. Do not commit, push, publish or deploy. Human approval is required for any external side effect.
7. Keep model-only comparisons separate from product comparisons (for example, custom agent versus another coding product). Disclose unavoidable tool and environment differences.

## Scoring

Weights are fixed in the manifest before evaluation: functional correctness 45%, regression-free validation 25%, code understanding/root-cause 10%, maintainability/API contracts 8%, security/concurrency 7%, efficiency/human intervention 5%.

A missing validator is **not** a pass. Security or concurrency defects cap the relevant task at fail even if happy-path tests pass. Report per-task outcomes and aggregate pass rates with run-to-run variance; do not infer model superiority from a single run.

## Failure taxonomy

Classify observed failures as model reasoning, retrieval, context truncation, tool schema, provider protocol, orchestration/state, unsafe execution, security/concurrency, or validation. Attach sanitized trace IDs and evidence. Never include prompts, source secrets, raw credentials, or unredacted tool payloads in benchmark records.

## Alternatives considered

- Live upstream branch: rejected because the source changes and invalidates comparisons.
- Latest stable release tag: selected as an immutable, reviewable baseline, while retaining the source commit in the manifest.
- Synthetic tasks only: rejected as the sole evidence because it can miss real API behavior; use synthetic fixtures for controlled fault injection alongside pinned-tree navigation/build tasks.

The first run should validate fixture reproducibility and task clarity before collecting model scores. No baseline score is published until all ten tasks have objective validators and the runner captures the required metadata.
