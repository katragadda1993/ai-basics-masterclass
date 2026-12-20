# Session 41 — MCP SDK redirect security floor

Date: 2026-12-20

## Repository inspection

Read the current main-branch implementation matrix, production SDK dependency manifest, isolated SDK v2 probe manifest, HTTP client adapter, and prior security documentation. The production client is pinned to mcp==1.30.0; the experimental v2 probe is pinned to mcp==2.4.0.

## Current public security finding

The official MCP Python SDK published GHSA-5h93-6whr-6q8j / CVE-2026-116685 on 2026-10-02. Affected SDK ranges were v1 >=1.8.0,<1.30.0 and v2 >=2.0.0,<2.2.0. Cross-origin redirects could forward custom headers and 307/308 request bodies. Patched releases are v1.30.0 and v2.2.0.

Both repository pins already meet the fixed-version floors. I did not bump dependencies unnecessarily.

## Shipped artifact

- agent-platform/tests/test_dependency_security_contract.py: regression test parses both project manifests and rejects SDK pins below patched floors.
- agent-platform/docs/MCP_SDK_REDIRECT_SECURITY.md: advisory impact, fixed versions, deployment controls and verification limitations.
- agent-platform/IMPLEMENTATION-MATRIX.md: records the dependency floor and separately tracks the missing runtime redirect test.

## Alternatives considered

1. Downgrade or leave versions unconstrained: rejected; would reintroduce known credential/body forwarding risk.
2. Blindly bump both SDKs: rejected; both pins are already fixed, and a version-only change would add churn without improving this specific issue.
3. Keep exact fixed pins and add a manifest regression guard: selected. A real two-origin transport test remains a separate next step.

## Verification

GitHub writes and read-backs were completed. The new Python test was not run: this connector session has no local checkout/runtime. No pytest, Ruff, mypy, dependency scanner or runtime redirect test pass count is claimed.

Run locally:

    cd agent-platform
    pytest -q tests/test_dependency_security_contract.py

## Remaining risks

- SDK patch floors do not prevent DNS rebinding, malicious MCP server behavior, SSRF, or unsafe proxy configuration.
- The custom stateless HTTP adapter still needs a two-origin redirect test.
- No production UI, task engine, model gateway, Docker packaging, or VS Code extension is delivered yet.
- No benchmark execution or measured token/latency result was produced.

## Next milestone

Add a deterministic two-origin HTTP fixture that attempts a 302/307/308 cross-origin redirect with a sentinel credential and request body. Assert that neither reaches the redirect target for the SDK-v1 transport and custom stateless adapter, then run the complete MCP approval and provider contract suite in a clean checkout.
