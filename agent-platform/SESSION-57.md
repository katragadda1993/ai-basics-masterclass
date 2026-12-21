# Session 57 — Consequential MCP risk floor

Date: 2026-12-22

## Repository inspection

Inspected the default-branch commit history, MCP catalog normalization, invocation gate, durable approval stores, and existing GitHub fixture tests. The existing dispatch boundary already requires grants and one-use, argument/policy-bound approvals for non-read calls. The catalog defaulted unknown tools to write, but allowed an explicit read override for any name, including obvious high-impact actions.

## Design choice

Considered three alternatives: (1) trust operator overrides completely, (2) classify solely from untrusted server descriptions, or (3) apply a conservative name-based minimum risk and retain explicit operator review. Chose (3). Descriptions are untrusted and natural-language classification is not a reliable authorization boundary. The risk floor is deterministic and cheap; it may over-classify a custom tool, which is safer than under-classifying it. Operators can raise risk but cannot lower the built-in floor.

## Shipped

- Added a conservative consequential risk floor to MCP catalog normalization.
- High-impact tokens include approve, deploy, delete, destroy, disable, grant, merge, publish, purchase, release, remove, revoke, send and transfer; PR creation and push operations are also covered.
- Tool server metadata and risk overrides cannot downgrade matching tools to read or ordinary write.
- Unknown tools remain write by default.
- Added parameterized regression tests for high-impact names, default classification, upward classification and unknown-tool fallback.
- Updated the implementation matrix and product README.

## Current MCP public specification

Looked up the current public MCP specification on 2026-12-22. The 2026-07-28 revision makes the core stateless and changes Streamable HTTP: no protocol-level session, no standalone GET event stream, each request is a POST, responses may be JSON or request-scoped SSE, and requests carry protocol version and routing metadata headers. Older Streamable HTTP versions still need explicit compatibility handling.

Official references:
- https://modelcontextprotocol.org/specification/2026-07-28/basic/transports/streamable-http
- https://modelcontextprotocol.org/specification/2026-07-28/changelog
- https://blog.modelcontextprotocol.io/posts/2026-07-28/

The repository's SDK pin and compatibility migration were not changed in this session. Current transport behavior must be tested before claiming 2026-07-28 support.

## Security and failure handling

The heuristic is not a complete semantic classifier. It does not make custom server descriptions trustworthy and does not replace per-tool operator review, least-privilege grants, or exact-argument approvals. An ambiguous custom tool remains write by default. The consequential label is enforced by the existing host grant and approval path, not by model output.

## Verification

GitHub connector operations successfully updated source, tests, README and implementation matrix. Runtime Python execution was unavailable in this connector-only environment. No pytest, Ruff, mypy, MCP integration or smoke-test pass is claimed.

Suggested focused local command:

```bash
cd agent-platform
pytest -q tests/test_mcp_consequential_risk_floor.py tests/test_mcp_github_write_approval.py tests/test_mcp_invocation.py
```

## Benchmark impact

No benchmark was run. No model accuracy, token, latency or workflow-success improvement is claimed.

## Next milestone

Run the focused MCP security tests in a Python environment, then connect the same risk/approval gate to the MCP settings and approval API. Continue the provider protocol contract suite and evaluate MCP SDK v2 compatibility separately from current SDK-v1 support.
