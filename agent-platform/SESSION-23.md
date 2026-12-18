# Session 23 — Correct MCP header whitespace encoding

Date: 2026-12-18

## Repository inspection

Read back SESSION-22, the stateless Streamable HTTP adapter, its unit tests, catalog, invocation gate, registry and product README. The current official MCP Streamable HTTP specification is dated 2026-07-28. The most concrete defect found was in the required Base64 sentinel encoding for HTTP header values.

## Shipped

- Fixed `_encode_header_value` in `agent_platform/mcp/stateless_http.py`: leading or trailing whitespace now forces Base64 sentinel encoding, even when every character is otherwise visible ASCII or horizontal tab.
- Preserved valid interior ASCII spaces and tabs without encoding.
- Added explicit regression assertions to `tests/test_mcp_stateless_http.py`.
- The existing regression test also checks non-ASCII, embedded newline and sentinel-collision values.

## Why this matters

The 2026-07-28 MCP specification requires Base64 encoding when a value contains non-ASCII/control characters, leading/trailing whitespace, or collides with the sentinel pattern. Previously, the implementation accepted leading/trailing spaces as plain header values. That is non-conforming and can create ambiguous header parsing/routing behavior between intermediaries and the MCP server.

Reference: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx (sections “Value Encoding” and “Client Behavior”).

## Design alternatives

1. Encode every header value — safe but needlessly opaque and not the specified canonical representation.
2. Reject leading/trailing whitespace — avoids unsafe headers but rejects valid MCP parameter values.
3. Apply the specification's sentinel encoding only when required — selected; preserves readable safe values and correctly transports all valid strings.

## Security and failure analysis

- CR/LF and non-visible characters are encoded before entering HTTP headers.
- Sentinel-looking user data is itself encoded, avoiding ambiguity.
- Header extraction still uses the exact schema obtained from the trusted local catalog path; tool descriptions and model-provided schemas are not authority.
- HTTP redirects remain disabled by the adapter.
- A timeout/cancellation, retry, OAuth and protocol negotiation suite is still outstanding.

## Changed paths

- `agent-platform/agent_platform/mcp/stateless_http.py`
- `agent-platform/tests/test_mcp_stateless_http.py`
- `agent-platform/SESSION-23.md`

## Verification

GitHub accepted both source and regression-test commits; post-write read-back is required and will be checked. The GitHub connector does not provide this repository's Python runtime, so pytest, Ruff and mypy have **not** been run. No test pass count is claimed.

Run locally:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_mcp_stateless_http.py tests/test_mcp_stateless_header_params.py tests/test_mcp_stateless_local_server.py
ruff check agent_platform/mcp tests
mypy agent_platform/mcp
```

## Benchmark impact

No coding-agent benchmark was run. This is a targeted MCP transport correctness/security fix; it adds a regression test but does not demonstrate agent/model benchmark gains.

## Status and remaining risks

- Implemented: corrected header encoder and regression coverage.
- Runtime-tested: pending.
- Experimental: stateless MCP 2026-07-28 HTTP adapter.
- Planned: official SDK interoperability, full protocol version negotiation/backward compatibility, MRTR, streaming progress delivery, subscriptions, OAuth, reconnect/cancellation tests, and complete MCP resource/prompt lifecycle.
- GitHub MCP server credentials are not configured by this change.
- Product web UI, task engine, model gateway, Docker deployment and VS Code extension remain incomplete.

## Next milestone

Add explicit timeout and cancellation regression tests around the stateless HTTP request path, then integrate stateless discovery into the registry with catalog refresh/invalidation. Keep provider/model capability probes and the fixed Linux kernel benchmark in the next product milestones.
