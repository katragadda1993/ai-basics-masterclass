# Session 53 — Strict and bounded provider tool arguments

Date: 2026-12-21

## Inspection and decision

Inspected the current provider normalization boundary, stream assembler and tests. Streaming tool arguments already have size and count budgets, but non-streaming tool calls did not. Python's default JSON decoder also accepts non-standard NaN/Infinity values and silently keeps the last value for duplicate object keys.

Considered (1) trusting the provider's schema validation, (2) applying JSON Schema only after parsing, and (3) enforcing strict JSON syntax plus bounded payload sizes at the normalization boundary. Selected (3): it is provider-neutral, happens before dispatch, and closes ambiguity/resource gaps regardless of provider behavior.

## Shipped

- Added configurable positive limits for argument length and tool-call count.
- Rejected duplicate JSON object keys.
- Rejected non-standard NaN/Infinity constants.
- Converted deeply recursive parser failure into a protocol error.
- Added regression tests for ambiguous JSON, non-standard constants, size/count bounds and invalid limit configuration.
- Updated the implementation matrix.

## Security and recovery

Malformed provider output is rejected before any tool dispatcher sees it. Limits are deliberately configurable but have conservative defaults. The limits apply to decoded argument strings; transport-level response-size limits must still be enforced by provider adapters.

## Verification

GitHub content update and read-back are available; no local shell was exposed. pytest, Ruff and mypy were not run. No passing test count is claimed.

Suggested commands:

```bash
cd agent-platform
pytest -q tests/test_provider_contracts.py
ruff check agent_platform/provider_contracts.py tests/test_provider_contracts.py
mypy agent_platform
```

## Benchmark impact

No benchmark was run. This is a protocol/security hardening improvement, not a measured model-quality or latency gain.

## Next milestone

Add cross-provider contract adapters and probe tests for Responses-style calls and streaming; keep capability evidence explicit and avoid treating a successful connection as proof of feature support.
