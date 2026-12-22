# MCP SDK and protocol compatibility

**Status:** dependency floor updated; runtime compatibility not yet executed in this repository environment.

## Supported baseline

- Python: 3.11 or newer.
- Python MCP SDK: `mcp>=2.4.1,<3`.
- Current SDK v2 protocol revision: `2026-07-28`.
- Transports exposed by the official SDK: stdio, Streamable HTTP, and legacy SSE.
- The SDK v2 documentation states that it serves the 2026-07-28 revision and earlier revisions; its client discovery path probes the modern protocol and falls back to the older initialize handshake where needed.

The minimum was raised from 2.0.0 to 2.4.1 because the 2.4.1 release includes bounded JSON decoding, bounds for elicitation multi-select lists, and bounded Rich log formatting. The 2.4.0 release also includes the new OAuth client and credential-binding changes. These are upstream SDK properties, not proof that this application has completed OAuth or protocol conformance testing.

## Compatibility policy

- Do not treat an SDK version range as a conformance result.
- Keep server transport configuration explicit; do not silently downgrade transport security.
- Unknown server capabilities remain unknown until discovered and tested.
- Pin exact resolved dependencies in a committed lockfile before release. This repository currently has no `agent-platform/uv.lock`; reproducible installation is therefore incomplete.
- Before enabling OAuth, verify issuer/resource binding, token storage, refresh, redirect policy, and secret redaction with integration tests.
- Do not enable SSE merely because the SDK supports it; the product's configured transport set currently exposes stdio and Streamable HTTP.

## Reproduction

From `agent-platform/`:

```bash
python -m pip install -e '.[dev]'
python -c 'from importlib.metadata import version; print(version("mcp"))'
pytest -q tests/test_mcp_manager.py
pytest -q
```

The expected installed SDK version is 2.4.1 or later in the 2.x line. Run the full test suite and the MCP mock-server acceptance tests before declaring the upgrade verified.

## Upstream references

- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/
- https://py.sdk.modelcontextprotocol.io/v2/
