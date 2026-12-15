# Product status addendum — 2026-12-15 (repeatable local quality gate)

## Shipped

Added scripts/quality_gate.sh as a fail-closed local gate. It verifies required developer tools are present, then runs dependency consistency, Ruff formatting/lint, strict mypy and the full pytest suite. It also runs pip-audit and Bandit when installed; missing scanners return exit code 3 and an explicit INCOMPLETE result rather than a false green.

Added docs/QUALITY_GATE_SCRIPT.md with exact setup/run commands and gate limitations. The existing QUALITY_GATES.md was preserved. Curriculum and workflow-platform/ prototype remain untouched. No hosted CI was added.

## Alternatives

1. Hosted CI workflow — rejected because hosted CI is explicitly disallowed.
2. Permissive script silently skipping scanners — rejected because it creates misleading green results.
3. One local fail-closed script with transparent incomplete status — selected.

## Failure and adversarial analysis

- Missing required tools exits 2 before checks.
- Any required check failure stops immediately.
- Missing security scanners exits 3 after core checks and reports incomplete.
- The script does not install packages, access the network itself, or modify source.
- pip-audit performs its own network-dependent advisory lookup; run it in an approved environment.
- These checks do not replace clean-install/upgrade tests, SBOM/license review, secret scanning, container hardening, protocol interoperability or release sign-off.

## Verification and benchmark impact

GitHub accepted the script. This connector run has no checked-out working tree or Python runtime, so it was not executed; Ruff, mypy, pytest, pip-audit, Bandit and application smoke tests were not run. No test pass, benchmark score or production-readiness claim is made. No benchmark results changed.

## Next milestone

Run the gate in a clean local checkout and fix actual failures. Continue authenticated approval inbox identity/CSRF and durable redacted review-record work before enabling approval decisions. Then implement the benchmark runner and seeded kernel fixtures without weakening pinned-source/network-deny requirements.
