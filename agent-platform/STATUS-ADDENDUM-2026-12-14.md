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


## Scheduled increment — provider metadata validation hardening

### Shipped

- Tightened the Ollama capability mapper so malformed `model_info` is rejected instead of silently treated as an empty object.
- Context length is now accepted only from string-keyed `*.context_length` fields with a positive, non-boolean integer. Python's `bool`-is-an-`int` behavior previously meant `true` could be reported as a context length of 1.
- Replaced assigned lambdas in the mapping routine with typed local functions to avoid the Ruff E731 lint rule.
- Added regression tests for boolean, zero, negative, string and null context values, plus malformed `model_info`.

### Verification

- GitHub accepted the source and test updates:
  - `2e3d7acd65708f01373b0944c37181ca41a0e723` — reject invalid Ollama context metadata
  - `5f26471b11dcc6594f448d92be2e8cb93e82a911` — lint-clean typed helper functions
  - `01b87a691dbd568b483e2bd3a4d62b8c09fa5bb2` — regression tests
- **Local execution remains unavailable in this run**: no checkout/runtime was attached. Pytest, Ruff, mypy, security/dependency scans and app smoke checks were not run. These commits are not represented as test-passing.
- No hosted CI was created or enabled. Existing curriculum and `workflow-platform/` prototype were not changed.

### Status matrix

| Area | Status | Evidence / gap |
|---|---|---|
| Ollama metadata profile | Implemented; regression tests added, execution unverified | Conservative unknown/unsupported states; context metadata now strictly typed |
| Chat tool-call normalization | Implemented; tests present, execution unverified | IDs, multiple calls, JSON object arguments and finish-reason consistency |
| Streaming assembly | Implemented; tests present, execution unverified | Interleaved tool fragments, bounds, terminal events and truncation rejection |
| Diagnostic trace schema | Implemented; tests present, execution unverified | Bounded metadata and secret redaction |
| General coding benchmark | Specification present | No executable harness or baseline report |
| Linux kernel/driver benchmark | Fixed v0.1 manifest and manifest tests present | No sandbox runner, fixtures or model baseline |
| MCP approval inbox | Design accepted; implementation pending | Do not expose approval decisions until authenticated operator identity, CSRF and audit are implemented |
| GitHub MCP server | Not configured | Native GitHub connector availability is not evidence of an MCP server connection |

### Design alternatives and falsification

For capability discovery, the implementation distinguishes (1) provider-declared metadata, (2) active behavioral probes, and (3) unknown capability state. Treating model-family documentation as proof was rejected; active probes against every feature were deferred because probes may have side effects or incur cost. The current Ollama profile is metadata-derived, not a full runtime contract test. The new tests specifically falsify unsafe numeric coercion; the next falsification step is executing mocked and opt-in live contract tests against more than one API protocol.

### Next milestone

Run the complete local quality gate from a clean checkout; add a deterministic no-model benchmark runner and evidence schema; then implement an authenticated, read-only approval inbox before enabling any approval-decision route. Keep external writes denied until that boundary is tested end-to-end.
