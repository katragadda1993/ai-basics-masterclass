# Session 21 — Bind stateless MCP header extraction to approved catalog schema

Date: 2026-12-18

## Repository inspection
Inspected the current MCP registry, catalog cache, shared invocation gate, stateless HTTP adapter, invocation tests and product README on the default branch. The catalog fingerprint already binds approval tickets to the full discovered tool definition and operator risk policy. The remaining gap was that the invocation gate called the generic two-argument transport method, so the experimental stateless HTTP adapter never received the schema needed for x-mcp-header extraction.

## Shipped
- Added an optional `call_tool_with_schema` transport hook to the stateless HTTP adapter.
- Updated the shared invocation gate to prefer that hook when available, passing the exact input schema returned by the active catalog lookup.
- Kept the standard two-argument `call_tool(name, arguments)` contract for existing stdio and SDK transports.
- Added regression coverage for schema propagation and backwards compatibility.
- Updated the README to accurately describe the new integration boundary.

## Security invariant
The hook is selected only after authentication, catalog lookup, schema argument validation, operator grant verification and (for writes) atomic approval-ticket consumption. The approval ticket remains bound to the catalog fingerprint. A changed schema therefore invalidates an outstanding approval before connection resolution or external invocation. The transport cannot choose a caller-supplied schema.

## Design alternatives
1. Change the common MCP connection protocol signature — rejected because it would break existing SDK and stdio adapters.
2. Use runtime signature introspection — rejected as brittle and difficult to audit.
3. Add a narrowly named optional schema-aware adapter hook — selected; legacy transports remain unchanged and the stateless adapter receives authoritative registry metadata.

## Changed paths
- `agent-platform/agent_platform/mcp/invocation.py`
- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_invocation.py`
- `agent-platform/README.md`
- `agent-platform/SESSION-21.md`

## Verification
GitHub writes and post-write read-back are available. Runtime Python tests, Ruff, mypy and live MCP interoperability are not executable through the GitHub repository connector; no runtime pass count is claimed.

Local verification:
```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_invocation.py tests/test_mcp_stateless_header_params.py tests/test_mcp_stateless_http.py
ruff check agent_platform/mcp tests
mypy agent_platform/mcp
```

## Remaining risks
- Stateless HTTP remains a partial experimental transport; it buffers request-scoped SSE and lacks full protocol negotiation, MRTR, live progress, resources/prompts, OAuth and reconnect semantics.
- No live local mock MCP server interoperability run was possible.
- The web UI, task engine, model gateway, VS Code extension and Docker deployment remain incomplete.
- No benchmark impact is measured in this session.

## Next milestone
Add a mock stateless HTTP MCP server and an end-to-end test proving the registry-discovered schema reaches the HTTP headers, invalid catalog changes invalidate approvals, and denied calls never resolve the transport.
