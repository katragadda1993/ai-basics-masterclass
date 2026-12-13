# Product status addendum — 2026-12-14 (kernel benchmark contract)

This addendum records the current scheduled engineering increment. It supplements the existing status tracker and does not rewrite the prototype history.

## Shipped

- Added `benchmarks/linux-kernel/tasks.v0.1.json`: ten fixed task classes, pinned upstream source metadata, explicit acceptance criteria, weighted scoring, hard-failure conditions and safe execution constraints.
- Added `tests/test_kernel_benchmark_manifest.py`: checks schema/version, pinned commit shape, task uniqueness/completeness, score total and external-effect restrictions.
- Updated `benchmarks/linux-kernel/README.md` with the machine-readable contract, scoring and truthful implementation status.
- The pinned commit was checked against the upstream GitHub commit API and resolves to Linux stable v6.12.121. It is not a signature-verification claim.

## Commits

- `99e4634cfe070f44ff42383a841a31df6f1fdf67` — benchmark task manifest
- `2d248f1b19993b747999b8f7138e317cf61e4e4f` — manifest invariant tests
- `5386d72bbcd4696507b9e8c21b135a8fd8a839fe` — benchmark README update

## Verification and limits

GitHub accepted all three commits. The local test suite, formatting, lint, typing, dependency/security checks and application smoke test were **not run** because this session has repository connector access but no local checkout/runtime. No test pass or release readiness is claimed. No hosted CI was added. No private kernel repository was assumed. No GitHub MCP credentials/server were configured.

The supplied patch's proposed v6.12.121 commit was independently resolved before use. The manifest is a benchmark contract only: no isolated fixture repositories, hidden gold patches, scoring runner, repeated-run aggregation or model baseline exists yet.

## Design choices and falsification

Three execution designs were considered:
1. Run tasks directly in the developer worktree — rejected because dirty state, credentials and accidental external effects contaminate results.
2. Run in a clean, network-denied, unprivileged disposable worktree/container (specified) — best isolation and reproducibility, with higher setup cost.
3. Run in a privileged full-system VM — rejected as an unsafe and expensive default for this initial benchmark.

The first design assumption to falsify is whether a container with network denied and no privileges can compile and execute the required task subset. The future runner must record resource ceilings and explicit skipped validation rather than weakening isolation silently.

Failure cases to test in the runner: interrupted build, disk exhaustion, timeout, process-tree cancellation, dirty fixture, malicious repository instructions, missing toolchain, model context truncation and repeated stochastic outcomes. Hidden expected outcomes must remain outside model-visible prompts.

## Next milestone

Add a deterministic runner with fixture checkout verification, per-task sandbox policy, machine-readable validation evidence and score aggregation; then establish a no-model/mock baseline before comparing configured providers. In parallel, execute the existing provider capability/stream contract tests in a real local environment and continue MCP approval-boundary remediation.
