# Linux benchmark baseline verification

The benchmark manifest pins Linux stable `v6.12.121`. A task run must not silently
benchmark a different checkout, a dirty tree, or a moving branch name.

Verify an already-present checkout before creating the disposable task worktree:

```bash
cd agent-platform
python -m scripts.verify_kernel_baseline /path/to/linux
```

The verifier is intentionally offline and read-only. It checks the exact full commit,
repository root, and clean status (including untracked files). It does **not** fetch,
checkout, reset, clean, or modify the supplied source. Prepare the pinned checkout
separately using a trusted Git remote, then run this verifier. Do not put credentials
in the remote URL.

A successful result reports `verified: true`, the exact commit and
`network_used: false`. A mismatch exits with status 2. Never "fix" a mismatch by
resetting a user's existing checkout; create a fresh disposable worktree instead.

Focused tests:

```bash
pytest -q tests/test_kernel_baseline_verifier.py tests/test_kernel_benchmark_manifest.py
```

## Why not fetch inside the evaluator?

Alternatives considered:
1. Fetch automatically when the tag is missing — convenient, but silently gives the
   evaluator network access and expands the attack surface.
2. Trust the tag string alone — unsafe because tags can move or be shadowed locally.
3. Verify an existing full object ID and clean tree, with network preparation as a
   separate operator action — selected for reproducibility and least privilege.

Failure cases covered: wrong commit, dirty/untracked tree, and non-Git directory.
This verifier does not establish that the upstream tag itself is authentic; operators
must obtain the source from the documented upstream and independently verify provenance.
