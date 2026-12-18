# Session 20 — MCP custom parameter header support

Date: 2026-12-18

## Repository inspection
Inspected the live default-branch stateless HTTP adapter, its regression tests, README and transport notes after Session 19. The stateless transport remains isolated from the registry and must not be described as production-ready.

## Shipped
- Added `agent_platform/mcp/header_params.py` with validation and extraction for the MCP 2026-07-28 `x-mcp-header` extension.
- Supports string, boolean and safe-integer parameters, including nested object properties reached only through JSON Schema `properties` maps.
- Omits missing and null values; converts booleans to lowercase strings; Base64-sentinel encodes unsafe HTTP values.
- Rejects invalid token names, duplicate names under case-insensitive comparison, unsupported primitive types, unsafe integers, and annotations reached through arrays, composition keywords, refs or other non-properties paths.
- Wired optional discovered input-schema extraction into stateless `call_tool(..., input_schema=schema)`.
- Filters malformed extension definitions out of `tools/list` without discarding otherwise valid tools on the same page.
- Added unit and HTTP transport contract tests.
- Updated the product README to describe the feature and its current wiring limitation.

## Design decision
Three alternatives were considered: reject the entire tools/list response when one tool has an invalid extension; silently ignore the invalid extension and expose the tool; or exclude only the malformed tool. The third was selected to follow the MCP tools contract while preserving availability of unrelated valid tools.

The schema is passed explicitly to call_tool rather than implicitly cached in the transport. This avoids a hidden stale-schema path, but registry integration must ensure the exact discovered schema is passed at invocation time. A future catalog fingerprint should bind the schema to the invocation and approval record.

## Changed paths
- `agent-platform/agent_platform/mcp/header_params.py` (new)
- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_header_params.py` (new)
- `agent-platform/tests/test_mcp_stateless_header_params.py` (new)
- `agent-platform/README.md`

## Commits
- `3ddf18eb098094965a78b18990602b0b1abdf906` — helper and schema validation.
- `ca00b58d49b6a0878363c05d5fa5a5b77f2cd952` — transport invocation forwarding.
- `93429c76dbd707148d82e3f4a565a92f9a7229a0` — extraction and validation tests.
- `2ca7f65213597d83dbdef35d7e91ad0b1051acde` — invalid-tool filtering.
- `525ac3516f3f2f41d91084395ce0e455bbab74b5` — HTTP transport integration tests.
- `2d8345361c90166d138397bedee26310bda0e508` — README status update.

## Verification
GitHub writes succeeded. Runtime checks were not available through the GitHub connector; pytest, Ruff, mypy, package installation and live interoperability remain unrun. No pass count is claimed. The new tests are authored only.

Recommended local checks:
```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_header_params.py tests/test_mcp_stateless_header_params.py tests/test_mcp_stateless_http.py
ruff check agent_platform/mcp/header_params.py agent_platform/mcp/stateless_http.py tests/test_mcp_header_params.py tests/test_mcp_stateless_header_params.py
mypy agent_platform/mcp/header_params.py agent_platform/mcp/stateless_http.py
```

## Remaining risks
- The stateless transport is not connected to the registry or approval gate.
- The caller must supply the exact discovered input schema to call_tool; no registry-level schema/catalog fingerprint binding exists yet.
- Request-scoped SSE is buffered, so progress is not live and stream closure/cancellation is not fully implemented.
- Protocol negotiation, MRTR, subscriptions, OAuth, resource/prompt APIs and live local-server interoperability remain incomplete.
- No real GitHub MCP server is configured or tested.
- No benchmark results are available.

## Next milestone
Wire stateless HTTP into the registry through the existing invocation/approval boundary, ensuring the exact discovered schema and catalog fingerprint are used for header extraction. Add tests proving unauthorized calls never resolve a connection and that a schema change invalidates approval before any external call.


## Post-implementation hardening
- Added a guard for JSON Schema union-valued type declarations. A malformed x-mcp-header type array now raises the intended ValueError rather than an unhandled TypeError.
- Added a regression test for union-valued type annotations.
- Updated the transport compatibility note to accurately describe custom header extraction and the remaining registry-wiring limitation.
- Additional commits:
  - `db1028f66ef369575c59830c51f359c9dd19fa02` — transport documentation.
  - `6df4be1d9e4cf095de72787e9582bb5ba9b47db7` — robust schema type guard.
  - `71631c32793c4b527749b5c0787786a06f6e55cd` — union-type regression test.
- Final GitHub read-back completed for all seven changed source, test, README, transport-note and session files. Runtime tests remain unexecuted.
