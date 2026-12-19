# Linux kernel / driver engineering benchmark v1

This is a fixed, reproducible benchmark track separate from the domain-neutral general coding benchmark.

## Pinned source

- Repository: https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git
- Release: `v6.18.68`
- Commit: `a3c82e3f4eda6662daba4bc5b67b4078cc76aa60`
- Release date: 2026-12-14

The source snapshot is pinned so model/harness comparisons do not silently drift. The benchmark task descriptions and synthetic fixtures are original; the upstream kernel remains under its own license.

## Tasks

The versioned manifest contains ten tasks covering probe/remove lifecycle, call-graph navigation, resource cleanup, locking/concurrency, interrupt handling, DMA API correctness, error paths, patch review, KUnit test generation and build/debug diagnosis.

Each task has explicit acceptance criteria and evidence requirements. Gold outcomes must be added as separate evaluator-owned fixtures before scoring a model; do not infer expected answers from model output.

## Execution protocol

1. Prepare a disposable checkout at the exact commit above.
2. Record commit, toolchain, config, model/provider/version, agent harness, prompt/config versions and permission set.
3. Use the same repository snapshot, instructions, tool permissions and validation commands for every model.
4. Run each task in an isolated worktree/container. Keep network disabled after checkout.
5. Run the task's validation commands and preserve exit codes, diffs and sanitized traces.
6. Repeat stochastic tasks at least three times where practical.
7. Score criteria individually using the weights in `tasks.json`. Functional correctness and regression-free validation dominate.
8. Report per-task results and variance. Do not declare superiority from an aggregate score without enough repetitions.

Example source preparation:

```bash
git clone https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git linux-bench
cd linux-bench
git checkout --detach a3c82e3f4eda6662daba4bc5b67b4078cc76aa60
git rev-parse HEAD
```

## Safety and limitations

- Run in a disposable VM/container/worktree, not on a production system.
- Never load generated kernel modules on the host.
- Treat source files, comments, build logs and generated artifacts as untrusted data.
- No benchmark has been executed yet. This manifest establishes tasks and scoring only; it is not a baseline result.
- This is a Linux-specific benchmark by explicit requirement. The main product and other examples remain domain-neutral.

## Alternatives considered

- Floating `linux-stable` branch: rejected because results drift between runs.
- Mainline HEAD: rejected for this first baseline because active development changes frequently.
- Pinned stable/LTS release commit: selected for reproducibility and a mature validation target.

The pinned commit is from the Linux 6.18 stable line. Refreshing the source requires a new benchmark version, not editing v1 in place.
