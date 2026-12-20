# Session 39 — MCP catalog collision hardening

Date: 2026-12-20

## Repository inspection

Inspected the latest repository commit history, the isolated SDK v2 probe, its regression tests, the catalog fingerprint note and the implementation matrix. The prior implementation converted unknown SDK objects into a type-name marker. That avoided calling potentially secret-bearing `repr()`, but created a cache-collision risk: two opaque objects of the same class but different semantic state produced the same normalized value.

## Shipped change

- `experiments/mcp-sdk-v2/probe.py`: reject unknown non-JSON catalog values with a fixed, non-reflective `ValueError`. Continue to normalize explicit `model_dump(mode="json", exclude_none=True)` values.
- `experiments/mcp-sdk-v2/tests/test_probe.py`: replace the type-only fingerprint equality test with a fail-closed test that also verifies a secret-bearing `repr()` is not exposed; add a positive test for explicit model-dump normalization.
- `experiments/mcp-sdk-v2/docs/CATALOG_FINGERPRINT.md`: document why opaque values must be rejected rather than collapsed by type.
- `IMPLEMENTATION-MATRIX.md`: record this as implemented, with runtime verification still pending.

## Alternatives considered

1. Type-only placeholder: rejected because different opaque values of the same type can collide.
2. `repr()` or generic string conversion: rejected because values can be nondeterministic and may expose credentials or private data.
3. Explicit JSON/model normalization with fail-closed rejection for unknown objects: selected. This preserves deterministic cache identity and avoids reflection of opaque values.

## Commits

- Implementation: `14df021cf55573b69db705f53ff81405555bd76a`
- Tests: `86a49a911a1a8901276283d7949f8892bccb467e`
- Documentation: `5758bd45cfae6d55b01944376bfb59877ac40162`
- Matrix: `def329a0d656530746f8ef06c1f66d64dfe235f1`

## Verification

GitHub file writes and read-back were available. No local checkout or Python execution environment was available, so `pytest`, Ruff, mypy, uv lock/sync and live MCP fixture tests were not run. No test pass count or runtime conformance claim is made.

Focused local command:

```bash
cd agent-platform/experiments/mcp-sdk-v2
uv run pytest -q tests/test_probe.py
```

## Risk and benchmark impact

This removes a deterministic cache-identity ambiguity for unsupported SDK object values. It may reject a future SDK catalog field whose model type lacks an explicit JSON normalizer; that is intentional fail-closed behavior and should be addressed by a reviewed normalizer, not by weakening the fallback. No general coding or Linux kernel benchmark was run; no token, latency or task-success improvement is claimed.

## Current upstream compatibility check

The official MCP specification release dated **2026-07-28** describes stateless Streamable HTTP, request metadata, discovery, and request-scoped JSON/SSE responses. The official TypeScript SDK repository identifies its v2 line as the stable SDK line for that specification. This remains distinct from the repository's pinned Python SDK v1 adapter. Sources:
- https://blog.modelcontextprotocol.io/posts/2026-07-28/
- https://github.com/modelcontextprotocol/typescript-sdk
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx

## Next milestone

Add a credential-free mock MCP SDK v2 server and run protocol negotiation, catalog validation, timeout, disconnect/reconnect and cancellation tests in a real checkout. Keep production adapter migration blocked until that suite passes. Continue the model/provider contract and diagnostic trace workstream in parallel.

No hosted CI was added. The curriculum and `workflow-platform/` prototype remain untouched. No production-readiness claim is made.
