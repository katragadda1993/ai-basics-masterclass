# Session 73 — strict capability evidence contract

Date: 2026-12-27

## Repository inspection

Inspected the current standalone product README, dependency pin, capability probe
runner, capability profile normalizer, provider capability tests, provider protocol
contract tests, and diagnostic trace implementation. The product remains an early
security-core slice; no web/task engine, Docker product deployment, or VS Code
extension is represented as complete.

## Shipped vertical slice

Fixed a silent adapter-contract failure in
`agent_platform.provider_capabilities.profile_from_probe`.

Previously, evidence keys not in the supported capability vocabulary were
silently ignored. A typo such as `tool_callng` could therefore produce a
well-formed profile in which the intended feature remained UNKNOWN. The
normalizer now rejects:
- non-mapping evidence;
- unknown feature names;
- non-string keys.

Missing known features still normalize to UNKNOWN, and ambiguous values are
still not coerced to booleans.

Changed paths:
- `agent-platform/agent_platform/provider_capabilities.py`
- `agent-platform/tests/test_provider_capabilities.py`
- `agent-platform/README.md`

Commits:
- implementation: `b9a067acbf5a47bfee7f680052119e54b55bdc28`
- tests: `66ea473a23f15e08d287c4ffba686542ddc20aec`
- README: `40110a010eb89c6aab900a69b443e78ad071106f`

The implementation and test files were fetched back from GitHub after commit.

## Design choice and falsifiable alternatives

1. Ignore unknown keys: rejected because a typo silently degrades evidence and
   makes adapter bugs hard to diagnose.
2. Preserve unknown keys as extension metadata: rejected for this typed,
   versioned capability vocabulary because consumers could disagree on meaning.
3. Fail fast on unknown keys while keeping omitted known features UNKNOWN:
   selected. This preserves forward-safe uncertainty for missing evidence while
   surfacing adapter/schema drift immediately.

Falsifier: if real adapters routinely return documented extension fields, define
a versioned extension namespace and test it explicitly rather than weakening
validation for arbitrary keys.

## Current public compatibility check

The official MCP Python SDK repository documents stdio, Streamable HTTP, SSE,
OAuth client support, and in-memory testing. The OpenAI Agents SDK MCP page
currently documents a dependency range `mcp>=1.19.0,<3` and says its v2
integration probes `server/discover` then falls back to legacy
`initialize` when necessary.

This does not establish compatibility for this product's direct MCP client,
custom HTTP adapter, redirect policy, secret handling, or approval lifecycle.
The product therefore retains its existing v1 pin pending local compatibility
tests; no dependency upgrade was made.

Sources:
- https://openai.github.io/openai-agents-python/mcp/
- https://github.com/modelcontextprotocol/python-sdk
- https://py.sdk.modelcontextprotocol.io/v2/

## Verification

- Repository inspection: completed.
- Implementation commit: confirmed by GitHub response and file read-back.
- Test commit: confirmed by GitHub response and file read-back.
- README commit: confirmed by GitHub response.
- Python/pytest: NOT RUN; GitHub connector does not provide a local Python runtime.
- Ruff/mypy/security audit: NOT RUN.
- Docker/application smoke test: NOT RUN.
- No pass count is claimed.

Run locally:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_provider_capabilities.py
ruff check agent_platform/provider_capabilities.py tests/test_provider_capabilities.py
mypy agent_platform/provider_capabilities.py
```

## Risk and benchmark impact

This closes a small but real model-capability data-quality hole. It improves
failure visibility but does not measure provider capability, task success,
latency, token cost, or model quality. No benchmark score improvement is claimed.

Remaining risks:
- MCP SDK v2 adapter migration remains unimplemented and untested.
- The full MCP approval/security suite still needs a local run.
- No authenticated full web product, native sandbox, Docker release, or VS Code
  extension is complete.
- Capability probes are adapter-supplied; an incorrect probe can still report
  false evidence, so capability results must remain separate from authorization.

## Next milestone

Implement the smallest isolated MCP SDK v2 client adapter behind the existing
transport-neutral registry interface. Add mock-server contract tests for
discovery, schema preservation, auth/redirect handling, cancellation and error
mapping. Keep v1 production behavior unchanged until the full suite passes.
