# Session 75 — offline benchmark worktree runner

Date: 2026-12-28

## Repository inspection
Re-read Session 74, the Linux kernel/driver v1 manifest and benchmark README. The prior artifact was specification-only: no executable way existed to validate the manifest or prepare a task workspace. The latest default-branch commits also include MCP audit-outage protection. No runtime test result was assumed.

## Shipped vertical slice
Added a standard-library-only offline runner:
- Validates benchmark identity/version, ordered ten-task IDs, pinned commit format, network/write prohibitions and exact score-weight set/sum.
- Prepares a detached task worktree only from an already-present checkout at the exact pinned SHA.
- Refuses mismatched source, existing workspace, and workspaces that overlap or contain the source checkout.
- Does not fetch/clone, execute manifest-provided commands, commit, or push.
- Added subprocess tests for valid manifest, pinned-SHA rejection and existing-workspace rejection.

Changed paths:
- `benchmarks/linux-kernel-driver/runner.py`
- `benchmarks/linux-kernel-driver/README.md`
- `tests/test_linux_kernel_benchmark_runner.py`
- `SESSION-75.md`

## Design choice
Alternatives: (1) clone/fetch inside runner (rejected: hidden network and mutable inputs); (2) invoke validator commands stored in task JSON (rejected: repository/manifest content is untrusted executable input); (3) offline runner over operator-provided checkout with exact SHA and detached worktree (selected).

## Verification
Source files were authored and committed through the GitHub connector. This environment does not expose a local Python checkout/runtime; pytest, Ruff, mypy, compileall and a real kernel worktree preparation were not executed. No runtime pass count or benchmark score is claimed. Tests are committed for local execution.

## Risks and next milestone
Task fixtures, reviewed operator-owned validators, model execution harness, run metadata and aggregation remain absent. The product still pins MCP SDK v1.30.1 while the official public SDK documentation now identifies v2 as the stable line (v2.4.1 current release); migration must be isolated and contract-tested. Next: add a dedicated v2 client adapter compatibility test without disturbing the v1 production path, then implement reviewed validators for the first synthetic fixture task.
