# Session report — 2026-12-15: approval review contract

## Delivered

- Added `schemas/approval-review-v1.schema.json`, a strict JSON Schema 2020-12 contract for bounded, non-secret approval review metadata.
- Added `tests/test_approval_review_schema.py` with positive validation and negative cases for invalid risk/state/digests, bounds, bearer tickets, raw arguments, tool output, environment values and unknown fields.
- Added ADR-0006 documenting the persistence contract, rejected alternatives, failure modes and security gates.
- Verified all three files through GitHub fetch after their commits.

Commits:
- Schema: `77c22d534d8623b9f81e6894cdcd9c8fe8e63288`
- Stable schema URN: `9e9c899d31ac326c59bb836e598da6d3126402e7`
- ADR: `184539592b0e0ddae1599f8f28e6709112a91b7d`
- Contract tests: `d056c91a5d59fe7f962e269e6306eb4602a91a2e`

## Design alternatives

1. Persist raw arguments and redact only in the UI — rejected because secrets remain at rest and can leak through exports/logs.
2. Persist only a digest — rejected because the reviewer cannot understand the effect being authorized.
3. Persist a bounded, locally generated summary plus request/catalog digests — selected; safe summary generation and authenticated review remain mandatory.
4. CLI-only approval — retained as a possible interim path, but it does not meet the requested web workflow.

## Quality gate and evidence

- GitHub repository/file access: successful.
- New files re-fetched and SHA-verified: successful.
- JSON Schema validator, pytest, Ruff, mypy, security/dependency scans, API smoke tests: **not run**. This connector-only execution has no checked-out Python runtime. The test file is committed but no test pass is claimed.
- Benchmark impact: none measured; no benchmark task was run.
- No hosted CI was added or enabled. No curriculum or `workflow-platform/` prototype files were changed. No GitHub MCP server or credentials were configured.

## Remaining risks

The schema/test contract is not wired into SQLite approval issuance, does not provide trusted redaction, and does not implement an authenticated inbox, operator identity, CSRF, audit trail or decision API. Consequential invocation must remain unavailable over HTTP. Schema validation alone is not authorization.

## Next milestone

Implement atomic persistence of a redacted review record alongside ticket issuance, with rollback on partial failure and a strict safe-summary builder. Then implement local operator bootstrap/session and CSRF protection, with concurrency, restart, secret-leak and unauthorized-local-caller tests before enabling browser decisions. In parallel, execute the existing provider protocol/diagnostic tests and begin the benchmark runner only when a local checkout/runtime is available.
