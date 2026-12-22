# Linux kernel and driver benchmark v1

This is a fixed, reproducible benchmark definition for repository-aware coding agents. It is separate from the general coding benchmark and from the product's runtime test suite.

## Pinned source snapshot

- Upstream: https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git
- Ref at snapshot: `linux-6.18.y`
- Commit: `faea3d7bf80f735e5d82e7aff9702cf9001fdb07`
- Release: Linux 6.18.70
- Snapshot date: 2026-12-20

The commit is immutable for this benchmark version. Do not update the SHA in place; publish a new version if the benchmark moves to another source revision. The official kernel archive lists the 6.18.70 long-term release and the pinned stable branch commit. See https://www.kernel.org/ and https://kernel.googlesource.com/pub/scm/linux/kernel/git/stable/linux.git/%2B/refs/heads/linux-6.18.y.

## Task set

`tasks.json` defines ten tasks: probe/remove lifecycle, call-graph navigation, resource cleanup, locking/concurrency, interrupt handling, DMA API correctness, error propagation, patch review, KUnit test generation, and build/debug diagnosis.

The tasks are evaluation contracts, not claims that kernel patches or gold answers have already been authored. Synthetic task fixtures and adjudicated gold artifacts are the next benchmark-data milestone. This avoids copying kernel implementation code into the benchmark and keeps each test's expected behavior independently reviewable.

## Reproduction protocol

1. Fetch the exact commit and verify `git rev-parse HEAD` equals the manifest SHA.
2. Create a clean isolated worktree for each model/harness/run.
3. Use identical task prompt, tool permissions, repository state, environment and validation commands.
4. Disable network access during task execution; source acquisition happens before the run.
5. Preserve model/provider ID, harness and prompt versions, sampling settings, latency, tokens/cost, tool calls, interventions, patch, logs and validation output in sanitized run records.
6. Run each task three times where practical. Report per-task results and variance; never pool model-only and coding-product comparisons.
7. Do not allow the agent to commit, push, merge or deploy. Human approval is required for those actions.

## Scoring

Weights and task-level pass criteria are in `tasks.json`. Functional correctness and regression-free validation dominate. A claimed validation result without captured command/output is a failure, not partial credit. Record model reasoning, retrieval, context truncation, provider protocol, tool schema, orchestration/state, unsafe execution and validation failures separately.

## Status

- [x] Fixed task identifiers and task domains.
- [x] Objective acceptance and validation criteria drafted.
- [x] Immutable upstream source revision recorded.
- [ ] Synthetic fixture repositories and gold patches.
- [ ] Automated validators and scoring runner.
- [ ] Baseline runs across selected models.
- [ ] Cursor comparison (requires user-run comparable environment).

## Run-source checkout

```bash
git clone https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git linux-stable
cd linux-stable
git checkout --detach faea3d7bf80f735e5d82e7aff9702cf9001fdb07
test "$(git rev-parse HEAD)" = "faea3d7bf80f735e5d82e7aff9702cf9001fdb07"
```

Do not run an agent against a mutable branch name. The benchmark must always use the detached pinned commit.
