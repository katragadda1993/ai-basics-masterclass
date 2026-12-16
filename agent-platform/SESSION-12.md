# Session 12 — MCP security core implementation

Date: 2026-12-16

## Repository inspection

Inspected the current recursive Git tree and read the existing approval integration test, fixture and status record. The product folder previously contained only status notes and tests/fixture files; the imported `agent_platform.mcp` package did not exist. This session restores a minimal executable package instead of adding another isolated test.

## Delivered

- `agent_platform.mcp.policy`: exact server/tool/risk grants.
- `agent_platform.mcp.catalog`: deterministic catalog and cache invalidation; operator risk labels are included in the digest.
- `agent_platform.mcp.approval_store`: SQLite WAL-backed, expiring, argument-bound, single-use approval tickets.
- `agent_platform.mcp.host`: schema validation, fail-closed grant checks, read-only invocation and approval-gated writes.
- `agent_platform.mcp.sdk_client`: allowlisted stdio process adapter using the official MCP Python SDK; bounded args and timeouts.
- Explicit fixture read/write labels and regression tests for annotation spoofing, exact grants, schema validation and cache invalidation.
- Pinned direct dependencies and installation documentation.

## Security design choice

Compared three approaches: trust MCP tool annotations (rejected because server metadata is untrusted); infer risk from tool names (rejected because names are ambiguous and spoofable); operator-owned risk labels stored with the catalog (selected). Unknown tools default to write and cannot be invoked without an exact matching grant and one-time approval. Approval is consumed before dispatch, preventing replay if a response is lost; this deliberately prefers at-most-once dispatch over automatic retry.

## Commits

- `781ff0db45b134eae38fa487ad98dce42e2cfd87` package root
- `99455bcb2ca827ad0f9a43fa2aada905536efb81` grants
- `c18dc90ce3f160d489cef1678c6f9cdebf009936` catalog
- `5e8c7642979f2178d67edb8cce3727d3c8b6fdf9` SQLite approvals
- `645df81137d8327b203b5d629e67a12e908ff814` MCP host
- `f27d38e4ea4fdcda053aac6efd222a5fce9a1b28` stdio adapter
- `628fa0b7adbb9a37911cac00c80c9d34102aa79d` pinned package metadata
- `e27b2d0038b5f490bd014b3b45a4505d49128b0c` fixture annotations
- `e541ba198dc2b306e807d5d63f353ee1fca9715e` approval integration test policy
- `6c4b6b57ab8b4917606b74f3885ec2935cec2381` negative/security tests

## Verification

GitHub writes were accepted. Source/test read-back was performed. No Python runtime is exposed by the repository connector: pytest, Ruff, mypy, install, dependency resolution and smoke tests were **not executed**. No test pass is claimed. No lockfile was generated.

## Remaining risks

The stdio adapter is only a narrow transport slice. It has no environment-secret reference manager, resource/prompt support, Streamable HTTP, OAuth, reconnect supervisor, cancellation API or OS-level process sandbox. SQLite ticket consumption is single-use but operator authentication/CSRF and an approval inbox are absent. MCP server tool catalogs can change after connection; callers must refresh before invocation. There is no full web app/model gateway yet.

## Next milestone

Add registry-backed server configuration and process lifecycle management with strict workspace/cwd validation, secret references and reconnect/cancellation tests. Then add modern Streamable HTTP compatibility against the current MCP protocol while retaining tested legacy interoperability. Do not claim application readiness until a clean install, quality gate and smoke test run locally.