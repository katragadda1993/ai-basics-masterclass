# Product status addendum — 2026-12-15 (offline kernel baseline verifier)

## Shipped

Added an offline, read-only verifier for the pinned Linux benchmark source:

- `scripts/verify_kernel_baseline.py` checks the full manifest commit, Git root and clean status including untracked files.
- It never fetches, checks out, resets, cleans or modifies the supplied repository.
- Added temporary-Git-repository tests for exact commit success, wrong commit, dirty/untracked checkout and non-repository input.
- Added operator documentation with invocation and provenance limitations.

GitHub accepted the files in these commits:
- `29d536410217ef859ad58ee3545c1df253492844` — verifier.
- `260e53b08289d55b0290f06a4011660d674d9b06` — tests.
- `da56e322653124bdba7e6ec931a2477b03340a06` — operator guide.

All three paths were fetched again from GitHub after creation. No curriculum or `workflow-platform/` files were touched.

## Design alternatives

1. Auto-fetch the pinned tag inside evaluation — rejected: violates the benchmark's network-deny execution boundary.
2. Trust the tag name — rejected: tags/refs are not immutable evidence.
3. Verify an existing exact commit and clean checkout offline, while keeping source acquisition a separate operator step — selected.

The trade-off is one explicit preparation step for operators in exchange for a deterministic, non-mutating verifier.

## Failure and adversarial analysis

- Wrong full commit: fail closed.
- Dirty or untracked source: fail closed; no automatic reset/clean.
- Non-Git path or Git command failure: sanitized failure, non-zero exit.
- Malicious repository hooks/config: this helper invokes only read-only Git inspection commands, but the evaluator must still use a disposable isolated worktree and constrained Git configuration.
- Upstream provenance: the verifier proves local object identity against the manifest, not that the downloaded object came from a trusted upstream. Operators must verify acquisition provenance separately.
- No network is used by the verifier; task execution remains network-denied by the manifest.

## Quality gate and truth

- GitHub create operations succeeded and all three new files were re-fetched.
- Python tests, Ruff, mypy, full suite, security scan and benchmark execution: **not run**. This connector session has no checked-out working tree or Python runtime.
- No test-pass, benchmark-score or deployment-readiness claim is made.
- No hosted CI was added.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_kernel_baseline_verifier.py tests/test_kernel_benchmark_manifest.py
ruff check scripts/verify_kernel_baseline.py tests/test_kernel_baseline_verifier.py
ruff format --check scripts/verify_kernel_baseline.py tests/test_kernel_baseline_verifier.py
mypy src
python -m scripts.verify_kernel_baseline /path/to/linux
```

## Benchmark impact

No model score changed. This creates a precondition that prevents benchmark runs from silently using a different source snapshot or a modified checkout. The task runner, isolated worktree orchestration, golden validation fixtures and baseline model measurements remain outstanding.

## Next milestone

Add a deterministic task runner that consumes the manifest only after baseline verification, creates a fresh disposable worktree per task/repetition, enforces network-deny and command allowlists, captures sanitized evidence, and validates result records against the existing evaluation-run schema. Continue MCP approval identity/CSRF remediation as a separate security gate; do not expose approval decisions prematurely.
