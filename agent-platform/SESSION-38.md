# Session 38 — Reject ambiguous MCP catalog fingerprints

**Date:** 2026-12-20

## Delivered

Hardened the isolated MCP Python SDK v2 discovery probe's deterministic tool-catalog fingerprint.

The previous normalizer coerced dictionary keys to strings and Python's JSON encoder accepted NaN/Infinity by default. Those behaviors can make invalid or ambiguous catalog values appear canonical, undermining cache identity and invalidation. Duplicate/empty tool names also created ambiguous dispatch metadata.

The fingerprint now:
- rejects non-finite numeric values;
- rejects non-string object keys instead of coercing them;
- rejects empty or non-string tool names;
- rejects duplicate tool names;
- serializes with `allow_nan=False`.

Opaque unknown objects continue to be represented by type name only, never `repr()`, avoiding secret-bearing or unstable memory-address output.

## Changed paths

- `agent-platform/experiments/mcp-sdk-v2/probe.py`
- `agent-platform/experiments/mcp-sdk-v2/tests/test_probe.py`
- `agent-platform/experiments/mcp-sdk-v2/README.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`

## Commits

- Probe hardening: `7e0dc7c0e3a8e76e30effb3d20ec7311819489af`
- Regression tests: `6bae19ee38c3232ceb5f2ccf5b253fe9221d1417`
- Probe documentation: `c9cf848bc5f13ca221f9743592b9f483e7851058`
- Implementation matrix: `1e8bb957e42b788b325b37a994eb1f3416b27e20`

## Alternatives and security reasoning

1. Coerce all object keys to strings — rejected because keys such as `1` and `"1"` can collide.
2. Allow NaN/Infinity through Python's default JSON encoder — rejected because these are not valid JSON numbers and can yield non-portable fingerprints.
3. Reject malformed catalog values and ambiguous tool identifiers — selected; fail-closed behavior is safer for cache identity and dispatch.

The fingerprint is not an authorization boundary. The production grant/approval/audit layer must remain authoritative even when a catalog fingerprint is valid.

## Verification

- GitHub source/test/doc writes: successful.
- Runtime pytest: not run; the connected GitHub interface does not expose a local checkout/test runner.
- Ruff/mypy/uv lock: not run.
- No automated pass count is claimed.
- Final GitHub read-back: pending.

## Remaining risks

The SDK v2 probe remains isolated and experimental. Production MCP routing remains on the existing SDK-v1 adapter plus the separately implemented stateless HTTP path. Full MCP 2026-07-28 compatibility, SDK v2 lockfile, mock-server interoperability, cancellation/reconnect coverage and egress proxy verification remain incomplete. No GitHub MCP server is configured by this work.

## Benchmark impact

No coding benchmark ran. No model quality, latency, token or task-success improvement is claimed.

## Next milestone

Build the SDK v2 fixture-based interoperability tests around discovery, malformed catalogs, pagination, timeout and reconnect; generate and verify the transitive lockfile in a real checkout before considering production routing.

No hosted CI added; curriculum and `workflow-platform/` prototype untouched; no production-readiness claim.
