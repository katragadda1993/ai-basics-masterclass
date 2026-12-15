# Product status addendum — 2026-12-16 (approval review display-secret coverage)

## Shipped

Extended the conservative secret-like value denylist used by `validate_approval_review` for the two human-readable approval fields (`summary` and `destination`). It now recognizes additional common credential shapes: Slack tokens, npm tokens, Google API keys, and Stripe live/test secret and restricted keys. Existing GitHub, GitLab, AWS access-key ID, generic bearer/API-key/password/secret, OpenAI-style and private-key marker patterns remain.

Added parameterized regression cases for each added format and changed the control-character case to include an actual newline, rather than the two printable characters backslash+n. This is important: a regression test must exercise the property it claims to cover.

Commits:
- `fcc8678c02dd3beac0a6ece2b83b71597b3ccf93` — initial pattern extension (subsequently corrected).
- `7382831a10ad81ae203d866889b82dd019888c0e` — additional test cases.
- `88b365af975bc804b03618dfc1a53e144a2f9bba` — corrected regex escaping so whitespace/control patterns are active.
- `fd07a68fdd25c09f862e59a6bc94b750b4ad3ff1` — corrected newline regression fixture.

The latest source and test blobs were fetched back from GitHub after writes. No curriculum or `workflow-platform/` prototype paths were changed.

## Design alternatives

1. Store raw arguments and scrub them later — rejected: credentials remain in persistent records, exports and future logs.
2. Attempt to redact arbitrary tool arguments with a broad generic scanner — rejected for this slice: false negatives and false positives make it unsuitable as a substitute for a defined review DTO.
3. Keep approval-review records restricted to bounded, trusted summary/destination fields and reject known secret-shaped values there — retained. Raw arguments must never enter this record at all.

The denylist is defense in depth, not proof that a string is non-secret. The stronger invariant remains that the review record is generated from trusted local policy and contains no raw arguments, headers, prompts, tool output or environment values.

## Adversarial and recovery analysis

- Common credential formats in display text are rejected before persistence/rendering.
- Control characters, including actual newline characters, are rejected to prevent line/record spoofing.
- False-positive risk exists for text that resembles a token; fail closed and require a safer, non-sensitive summary.
- Unknown credential formats may evade the denylist; never rely on this detector to sanitize arbitrary content.
- Ticket digest, catalog fingerprint, expiry and atomic single-use semantics are unchanged.
- No browser approval, invocation endpoint, or GitHub MCP access is enabled by this change.

## Verification truth

GitHub accepted the source and test updates, and the final blobs were fetched back. This connector-only run has no checked-out working tree or Python runtime. Therefore:
- Focused pytest: **not run**.
- Ruff formatting/lint and mypy: **not run**.
- Full quality gate, pip-audit, Bandit, secret scan and application smoke test: **not run**.
- MCP integration tests and model/kernel benchmarks: **not run**.
- No runtime pass, benchmark improvement, release or production-readiness claim is made.
- No hosted CI was added.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_approval_review_semantics.py tests/test_approval_review_schema.py
ruff check src/agent_platform/mcp/approval_review.py tests/test_approval_review_semantics.py
ruff format --check src/agent_platform/mcp/approval_review.py tests/test_approval_review_semantics.py
mypy src
./scripts/quality_gate.sh
```

## Benchmark impact and remaining risks

No model or agent benchmark score changed. This is a narrow approval-record safety improvement; it does not measure provider capability, task success, token cost or latency. The kernel benchmark remains a fixed specification without a validated baseline run.

The major security blocker is still ADR-0005/0006: authenticated operator identity/session, CSRF, transactional durable review-record wiring, audit, final catalog/schema revalidation and concurrent decision tests must all land before browser approvals are enabled. The next concrete milestone is that end-to-end approval boundary, while keeping consequential actions disabled until its full negative/failure matrix passes.
