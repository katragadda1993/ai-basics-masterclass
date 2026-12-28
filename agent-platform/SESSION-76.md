# Session 76 — isolated MCP SDK v2 client compatibility adapter

Date: 2026-12-29

## Repository inspection
Inspected the current main branch, Session 75, MCP registry, v1 stdio adapter, catalog normalization, configuration store, and project dependency pins. The production package remains pinned to mcp==1.30.1; the active registry expects an async context-manager connection exposing list_tools() and call_tool().

## Current public SDK findings
The official Python MCP SDK documentation identifies v2 as stable and documents mcp.Client(target, read_timeout_seconds=...), context-managed lifecycle, list_tools(cursor=...) with next_cursor, and call_tool(..., read_timeout_seconds=...). The official release page reports v2.4.1 on 2026-12-21. v2 is a breaking change and speaks protocol revision 2026-07-28; its migration guide must be followed before replacing v1.

Sources:
- https://py.sdk.modelcontextprotocol.io/client/
- https://py.sdk.modelcontextprotocol.io/whats-new/
- https://github.com/modelcontextprotocol/python-sdk/releases

## Shipped vertical slice
Added an isolated, import-lazy v2 adapter without changing the production v1 dependency or registry default. A later hardening commit bounds tool pagination to 1–1,000 pages and rejects repeated cursors:
- agent_platform/mcp/sdk_v2_compat.py
- tests/test_mcp_sdk_v2_compat.py

The adapter supports the v2 Client lifecycle, bounded request timeout configuration, complete paginated tool discovery, and tool invocation. Its target is deliberately supplied by the embedding policy layer; this adapter does not launch arbitrary commands or grant workspace/network permissions.

## Design alternatives
1. Upgrade the whole application to SDK v2 now — rejected because it is a major SDK/API and protocol revision change, and the v1 transport/auth/policy test suite has not been ported.
2. Keep v1 only and defer v2 work — rejected because it delays compatibility work and future migration evidence.
3. Add a separate v2 adapter behind the existing connection protocol — selected because it enables isolated contract tests without changing current production behavior.

## Adversarial and recovery considerations
- Adapter refuses operations outside its context-manager lifecycle.
- Pagination is exhausted until next_cursor is null; repeated/duplicate pages remain a server-level resource risk and need a bounded-page guard before production activation.
- Timeout does not imply a mutating tool did not execute; callers must not blindly retry consequential actions.
- Server-returned descriptions/results remain untrusted and must pass existing catalog validation and approval dispatch.
- This adapter is not yet wired into the application factory or enabled as a production transport.

## Verification
Authored tests for lifecycle, two-page discovery, timeout propagation, tool invocation, invalid timeout values, repeated-cursor rejection, and page-limit enforcement. Repository connector can commit/read back files but provides no local Python execution environment. pytest, Ruff, mypy, type checks, package install, and SDK v2 live interoperability were not executed. The three source/test/log artifacts and the two pagination-hardening updates were committed and read-back verification was performed through GitHub. No runtime pass count is claimed.

## Status and next milestone
Implemented: isolated v2 adapter and contract tests.
Not yet tested: execution against an installed official SDK v2 package and an in-process SDK v2 server.
Still planned: bounded pagination/repeated-cursor detection, SDK v2 stdio parameter construction through the allowlist factory, v2 transport/auth contract tests, and eventual v1-to-v2 migration ADR. Existing v1 runtime remains unchanged.
