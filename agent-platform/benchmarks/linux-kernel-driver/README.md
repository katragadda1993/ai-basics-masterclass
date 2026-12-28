# Linux kernel and driver benchmark v1

**Status: fixed specification and offline worktree preparation implemented; task fixtures, validators and model scores remain pending.**

## Immutable source snapshot

- Upstream: https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git
- Version: `6.18.71`
- Commit: `68322516d3972657bbf338e17fd1dcad276aa2ad`

## Offline runner

Validate the fixed manifest:

```bash
python benchmarks/linux-kernel-driver/runner.py validate
```

Prepare an isolated task worktree from a local checkout already at the exact pinned commit:

```bash
python benchmarks/linux-kernel-driver/runner.py prepare \
  --repo /path/to/linux-checkout \
  --workspace /tmp/agent-bench/LKD-01 \
  --task-id LKD-01
```

The runner is intentionally offline: it never clones/fetches, executes task-supplied commands, commits, or pushes. It refuses a mismatched checkout, an existing workspace, and a workspace nested inside or containing the source checkout. Each attempt needs a fresh workspace. Remove it with `git -C /path/to/linux-checkout worktree remove /tmp/agent-bench/LKD-01` after preserving result evidence.

This first vertical slice validates the manifest and prepares pinned worktrees. It does **not** execute task prompts or validators and cannot produce benchmark scores.

## Task set and scoring

See [tasks.json](v1/tasks.json). Ten tasks cover lifecycle, navigation, cleanup, concurrency, interrupts, DMA correctness, error paths, patch review, KUnit tests, and build diagnosis. Predeclared weights are in the manifest. Missing validators are not passes; security/concurrency defects fail the relevant task.

## Reproducibility and safety

Use identical source SHA, fixture revision, prompts, model/provider version, harness configuration, grants, validation commands and timeout for every comparison. Preserve all repeated attempts. Keep model-only and product/harness comparisons separate. Do not run task commands from untrusted manifests. A future validator runner must accept only operator-owned, reviewed command definitions, use argv without a shell, enforce timeouts, and record bounded sanitized output.

## Known gaps

- Synthetic fixtures and objective validators are not yet present.
- Task execution, repeated-run aggregation, model metadata, token/cost/latency reporting and confidence intervals are planned.
- The pinned kernel commit has not been checked out or built in this environment.
- No benchmark scores are claimed.
