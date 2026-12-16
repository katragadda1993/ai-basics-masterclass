# Session 14 — diagnostic trace foundation

Date: 2026-12-16

## Repository inspection

Inspected the current default branch before editing. HEAD was `ba2fcf939ec3a071f3cbfc87b5b85e067a07bf12`; the product folder still contains only the MCP security core, tests and tracking documents. No model gateway, evaluation harness or runtime app was present in the inspected tree.

## Shipped

Added:
- `agent-platform/agent_platform/diagnostics.py`
- `agent-platform/tests/test_diagnostics.py`

The diagnostic schema records a run ID, stage, outcome, stable failure category, provider/model identifiers, duration, token counts, tool-call count, cache hits and bounded metadata. It deliberately does not accept or store prompt bodies, tool arguments or exception messages. Metadata redaction masks secret-bearing keys and common bearer/API-token patterns, bounds nesting and list length, and limits strings. Failure classification uses stable stage/error identifiers rather than free-form exception text.

Updated `agent-platform/IMPLEMENTATION-MATRIX.md` to distinguish implemented source from runtime-tested behavior.

## Design decision

Three approaches were considered:
1. Persist raw provider exceptions and scrub them later — rejected because secrets can escape through novel formats.
2. Store full request/response traces — rejected because this creates unnecessary prompt, file and credential retention.
3. Store a structured allowlisted trace with stable error codes and bounded redacted metadata — selected as the smallest privacy-preserving diagnostic foundation.

This does not prove that every future provider adapter will redact correctly; adapters must avoid passing raw payloads into metadata.

## Tests authored

`tests/test_diagnostics.py` covers:
- bearer/API key/client-secret redaction, including nested metadata;
- stable classification for provider protocol, retrieval, execution and validation failures;
- unknown category fallback;
- bounded list size and recursion depth.

Commands run: none. The repository connector supports GitHub source writes/read-back but does not provide a Python execution environment. Pytest, Ruff, mypy, dependency/security scans and smoke tests remain pending. No pass count is claimed.

## Commits

- `0cada28e90560e9b91430d37dd0cd217953c07d3` add diagnostic schema
- `63c5b1d23dd4a2310ed56d200ede02fea3fb7dcb` add diagnostic tests
- `66b3abdfd35c59222761f7a117e611dbc985de63` update implementation matrix

All three changed paths were written through GitHub and the matrix update was verified by returned commit metadata. No local checkout, runtime execution or generated lockfile was available.

## Benchmark impact

No benchmark task was executed. This is enabling infrastructure for classifying provider protocol, retrieval, execution and validation failures consistently across model profiles. No comparative model-performance claim is made.

## Remaining risks

- Trace data still needs durable storage, retention controls, correlation with task/run state and UI export.
- Secret redaction is defense-in-depth, not a substitute for never logging credentials or raw provider payloads.
- MCP approval uncertainty after process crashes remains unresolved; do not retry a consumed approval automatically.
- The current MCP transport remains stdio-only and not claimed to conform to the 2026-07-28 Streamable HTTP revision.
- The product remains non-installable as a complete application.

## Next smallest milestone

Add model/provider capability profile contracts and deterministic mocked tests for tool-call IDs, malformed/truncated arguments, multiple calls, finish reasons, stream assembly and continuation after tool results. Continue MCP lifecycle/approval reconciliation work; do not replace the product roadmap with benchmark-only work.

## Local verification command

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q
ruff check agent_platform tests
mypy agent_platform
```
