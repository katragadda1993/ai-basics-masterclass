# Session 36 — Isolated MCP SDK v2 compatibility probe

**Date:** 2026-12-20

## Delivered

Added a separate read-only probe experiment under `agent-platform/experiments/mcp-sdk-v2/`:

- `probe.py` uses the official SDK v2 `Client` against Streamable HTTP or stdio.
- Records the negotiated protocol version and server capabilities.
- Lists tools and advertised resources/prompts without invoking any tool.
- Validates tool input schemas with Draft 2020-12 JSON Schema validation.
- Produces a deterministic SHA-256 fingerprint of the discovered tool catalog.
- Uses bounded timeout handling and suppresses raw exception messages to avoid leaking endpoint details.

The isolated project pins `mcp==2.4.0` and `jsonschema==4.25.1`. It does not alter the production SDK-v1 dependency graph.

## Files changed

- `agent-platform/experiments/mcp-sdk-v2/probe.py`
- `agent-platform/experiments/mcp-sdk-v2/pyproject.toml`
- `agent-platform/experiments/mcp-sdk-v2/README.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`

## Design decision

Considered three migration approaches:

1. Replace the production SDK-v1 adapter immediately — rejected due to breaking client/transport APIs and security regression risk.
2. Keep only SDK v1 — rejected as it blocks current protocol compatibility.
3. Isolate a v2 probe first, then migrate through compatibility tests — selected.

The SDK v2 migration guide confirms that v2 changes client APIs and replaces `httpx`/ `httpx-sse` with `httpx2`. The v2.4.0 release adds a built-in OAuth client, middleware, improved error types and transport reliability. These changes justify a separate migration boundary rather than a dependency-only bump.

## Verification

- Repository and prior session files inspected through GitHub.
- Three new files committed; implementation matrix updated.
- GitHub read-back verification: pending in this run.
- Python runtime tests: not run (no repository execution environment available).
- Dependency lock generation: not run; `uv.lock` is intentionally not fabricated.
- Lint, type checks, MCP fixture integration and security tests: not run.
- No hosted CI or automation schedule changes.

## Security and reliability limitations

- The probe performs catalog discovery only; it never invokes tools.
- Remote DNS-rebinding protection still requires the separately documented enforced egress proxy.
- OAuth is not configured by the probe.
- The SDK-v2 path is not connected to the production approval/grant/audit boundary.
- The direct dependency pins do not yet constitute a reproducible transitive lock.

## Benchmark impact

No general coding or Linux kernel benchmark tasks were executed. No measured benchmark result changed.

## Next milestone

Generate and review the isolated `uv.lock`, run the probe against two local fixtures (legacy and 2026-07-28 protocol), and add negative tests for invalid schemas, timeout, disconnect/reconnect and credential redaction. Only then consider wiring SDK v2 into the production registry.
