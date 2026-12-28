# Session 77 — MCP v2 adapter defensive validation

Date: 2026-12-29

## Repository inspection
Inspected current main-branch artifacts from Session 76, the v2 compatibility adapter, its tests, and agent-platform/pyproject.toml. Production remains pinned to mcp==1.30.1. The v2 adapter remains isolated and is not wired into the production registry/factory.

## Current public SDK check
Checked the official MCP Python SDK sources on this run:
- Latest release surfaced: v2.4.1, published 2026-12-21.
- SDK v2 is the stable line and requires Python 3.11+.
- v2 is a breaking API change; the official migration guide recommends keeping an explicit <2 pin until a project is migrated.
- v2 client supports context-managed Client usage and standard transports including stdio and Streamable HTTP.
- SDK v2 aligns with MCP protocol revision 2026-07-28 and supports earlier revisions.

References:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/get-started/installation/
- https://py.sdk.modelcontextprotocol.io/whats-new/
- https://py.sdk.modelcontextprotocol.io/migration/

## Shipped vertical slice
Hardened the isolated SDK v2 adapter:
- Reject a second __aenter__ while the connection is already open, preventing client replacement/leak.
- Validate tools/list page shape before extending results.
- Validate next_cursor shape and reject empty/non-string cursors.
- Retain repeated-cursor detection and bounded pagination.
- Validate non-empty tool names and mapping-shaped arguments before dispatch.
- Added regression tests for double-enter, malformed pages, invalid tool names, and non-mapping arguments.

Changed paths:
- agent-platform/agent_platform/mcp/sdk_v2_compat.py
- agent-platform/tests/test_mcp_sdk_v2_compat.py
- agent-platform/SESSION-77.md

## Design alternatives
1. Switch the entire application to SDK v2 now — rejected: v1 auth/transport/registry integration and security acceptance suite have not been ported.
2. Leave the adapter untouched until a complete migration — rejected: malformed responses and lifecycle misuse could be caught now at low cost.
3. Harden the isolated adapter and keep it non-default — selected: improves boundary robustness without changing production behavior.

## Security and recovery notes
- MCP tool descriptions and results remain untrusted; this adapter does not establish trust or permissions.
- Approval/authorization must remain outside the model and outside this adapter.
- Tool argument shape checks here are not a replacement for discovered JSON Schema validation in the registry.
- Timeout or cancellation on a mutating tool does not prove the remote action did not occur; consequential calls must not be blindly retried.
- Adapter remains inactive by default; executable allowlisting and workspace/network policy must be enforced by the embedding layer.

## Verification
GitHub connector writes succeeded and both modified source/test files were fetched again from main after the writes. Commits:
- Adapter: d971705858cf64e7c71991de229f62ea01cc976b
- Tests: 103bf32fbcf3b4fd978851b1cc52b04949323c61

No local Python execution environment was available. pytest, Ruff, mypy, package install, official SDK v2 interoperability, Docker smoke tests, and MCP server integration tests were not run. No pass count is claimed.

## Quality-gate result
- Repository inspection: completed.
- GitHub commit/write verification: completed for both changed files.
- Runtime/unit tests: not run.
- Static analysis/security scan: not run.
- General coding benchmark: no new measurement.

## Next milestone
Run the adapter contract suite against the actual official SDK v2 package and an in-process SDK v2 server. Then implement the SDK v2 stdio construction path only through the existing executable allowlist and add explicit MCP approval-boundary tests before enabling any v2 transport in production.
