# Product status addendum — 2026-12-15 (MCP current-spec compatibility review)

## Repository inspection

Inspected `katragadda1993/ai-basics-masterclass` on `main`. The standalone `agent-platform/` exists and remains separate from the curriculum and the `workflow-platform/` prototype. The latest product work already includes:
- Ollama metadata capability endpoint and API tests.
- Provider-neutral capability and diagnostics contracts plus mocked protocol/stream contract tests.
- MCP SDK transport adapter, lifecycle manager, catalog bounds and cancellation tests.
- Exact-request-bound, single-use approval tickets and a SQLite ledger with private-directory hardening.
- ADR-0005/0006, which correctly block a browser approval inbox until local operator identity, CSRF, durable redacted review records and authenticated decisions are implemented.

No repository source files were modified in this session. No curriculum or prototype files were touched.

## Shipped documentation improvement

Added [MCP 2026-07-28 compatibility checklist](docs/MCP_PROTOCOL_2026-07-28_COMPATIBILITY.md) in commit `f77006503ef6715faae208b71fb4f58821208897`.

It turns the current official Streamable HTTP revision into an explicit verification checklist: stateless POST request shape, required metadata headers, JSON/SSE response handling, cancellation by stream closure, protocol-version downgrade rules, and DNS-rebinding/egress risks. It distinguishes the repository's stated SDK support from conformance evidence and adds a failure-injection matrix.

## Design alternatives

1. Retain only the older session-oriented HTTP transport — rejected because it risks incompatibility with the 2026-07-28 revision.
2. Implement a bespoke JSON-RPC/SSE stack — rejected because it increases parser and protocol-maintenance risk.
3. Keep the official MCP SDK as the transport implementation and add wire-level contract fixtures for modern and explicitly supported legacy peers — selected.

The next experiment should deliberately test a modern stateless server, a legacy server, JSON and SSE response modes, cancellation, malformed streams and DNS/egress rejection. If the SDK cannot meet the modern wire contract, pin or adapt at the transport boundary rather than adding an undocumented fallback.

## Quality gate and actual results

- GitHub repository metadata and relevant source/docs were inspected successfully.
- Documentation file creation was accepted by GitHub; commit SHA verified from the write response.
- Python tests, Ruff, mypy, dependency/security scans, application smoke tests and runtime MCP tests: **not run**. This connector-only session has no checked-out working tree or Python runtime.
- No code-level pass claim, benchmark score, release claim or production-ready claim is made.
- No hosted CI configuration was added.

Suggested local focused gate:

```bash
cd agent-platform
pytest -q tests/test_mcp_sdk_client.py tests/test_mcp_sdk_listing_limits.py tests/test_mcp_manager.py
ruff check src tests
ruff format --check src tests
mypy src
```

## Risks and benchmark impact

- Modern Streamable HTTP conformance still needs wire-level tests; a README claim and SDK version are not proof.
- Host allowlisting alone does not pin DNS resolution; remote MCP needs an egress proxy or equivalent address validation.
- Browser approval remains deliberately unavailable until ADR-0005/0006 requirements are implemented end-to-end.
- No benchmark result changed. The documentation makes protocol incompatibility and ambiguous-write recovery falsifiable in the next acceptance suite.

## Next concrete milestone

Implement the approval-review persistence migration transactionally with ticket issuance, then authenticated local operator bootstrap/session + CSRF and strict Origin/Host checks. Keep approval and invocation endpoints disabled until the full ADR-0005/0006 test matrix passes. In parallel, add a mock Streamable HTTP peer for the 2026-07-28 stateless POST contract. Preserve the existing hourly automation and repository boundaries.
