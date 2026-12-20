# Session 42 — Reject external JSON Schema references from MCP catalogs

Date: 2026-12-20

## Repository inspection

Inspected the current main branch and the existing catalog normalization, MCP invocation gate, catalog validation tests, dependency pins and implementation matrix. The production MCP Python SDK is pinned to 1.30.0; the isolated v2 probe uses 2.4.0. Existing SDK pins meet the upstream patched floors.

## New public finding

Reviewed official advisory GHSA-rwrf-2pqf-9j8j / CVE-2026-116686, published 2026-09-28. Affected SDK ranges were v1 >=1.10.0,<1.30.0 and v2 >=2.0.0,<2.2.0. While validating tool results, the SDK's default JSON Schema resolver could fetch server-selected HTTP(S) references or read file URLs, and could block the event loop. Fixed releases are v1.30.0 and v2.2.0.

The project already satisfies the upstream dependency floors. I found a related application boundary: our own MCP input-schema validator uses jsonschema and accepted schemas without restricting external references.

## Shipped implementation

- agent-platform/agent_platform/mcp/catalog.py: recursively reject schema $id and non-fragment $ref/$dynamicRef values before validation.
- agent-platform/tests/test_mcp_catalog_validation.py: add negative tests for HTTPS, loopback HTTP and file URLs, both reference keywords, nested identifiers, and a positive test for local #/$defs references.
- agent-platform/docs/MCP_SCHEMA_REFERENCE_SECURITY.md: record the upstream advisory, application-level mitigation, trade-offs and limitations.
- agent-platform/IMPLEMENTATION-MATRIX.md: track the new security boundary without marking tests as executed.

## Design decision

Compared three approaches:
1. External schema resolution through a custom resolver — rejected due to SSRF, local-file read and blocking-I/O risks.
2. Reject all references — safer but needlessly breaks local schema composition.
3. Permit only in-document fragment references and reject $id — selected. It preserves common $defs reuse while preventing schema-directed I/O.

## Verification

GitHub writes succeeded and each changed file was read back. No local checkout or Python runtime was available in this connector session, so pytest, Ruff, mypy, dependency scanning and end-to-end MCP execution were not run. No test pass count is claimed.

Run in a local checkout:

    cd agent-platform
    pytest -q tests/test_mcp_catalog_validation.py tests/test_dependency_security_contract.py

Then run the full quality gate once available.

## Remaining risks

- This guards the platform's tool input-schema validation path. It does not replace the upstream SDK's patched output-schema validation.
- A schema with local fragment references can still be computationally expensive; schema byte limits remain important.
- No end-to-end MCP server fixture exercised the new guard in this run.
- Remote MCP DNS rebinding, OAuth lifecycle, server reconnect, browser UI, durable jobs, coding workflow, Docker and VS Code integration remain incomplete or experimental.
- No benchmark task was executed; benchmark impact is not yet measured.

## Next milestone

Run the new negative/positive schema tests in a clean local checkout and add a runtime fixture proving a malicious catalog cannot trigger network or file reads during argument validation. Then continue the two-origin redirect test and MCP approval boundary acceptance suite.
