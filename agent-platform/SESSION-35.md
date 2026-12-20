# Session 35 — MCP server release re-check

**Date:** 2026-12-20

## Delivered

- Re-checked the official Model Context Protocol servers release page.
- Confirmed signed upstream release v2.9.0, commit `27190e1`, dated 2026-12-18.
- Refreshed the recommended deployment pin for `mcp-server-fetch` from `2026.12.11` to `2026.12.18`, matching the latest package published in v2.9.0.
- Kept filesystem at `2.5.0` and Git at `2026.12.18`; preserved the documented security rationale for the earlier fetch fix (GHSA-hv7x-73r7-c6pf).
- Clarified that version floors are operator guidance, not proof of installation or runtime safety.

## Files changed

- `agent-platform/docs/MCP_SERVER_SUPPLY_CHAIN.md`
- `agent-platform/IMPLEMENTATION-MATRIX.md`
- `agent-platform/SESSION-35.md`

## Verification

- GitHub repository state inspected before editing.
- GitHub file updates succeeded; final commits recorded below.
- No package installation, signature verification, runtime test, lint, type check, or clean-install test was run. No local execution environment was used.
- No hosted CI was added; no automation schedule was changed.

## Design / security notes

Considered three update strategies: floating `latest`, retaining the prior exact pin, and advancing only to the newly reviewed exact release. Selected the exact release pin to avoid nondeterministic installs while keeping supply-chain claims evidence-based. A signed release commit authenticates the release commit, not every downstream package artifact; operators should still verify registry provenance/checksums and run the server in a least-privilege sandbox.

## Benchmark impact

No benchmark tasks were run and no measured benchmark result changed.

## Remaining risks

- Third-party packages are not bundled or runtime-tested.
- MCP SDK v2 migration and stateless HTTP adapter integration remain outstanding.
- DNS egress proxy deployment and connection-time destination enforcement remain operator responsibilities.
- The official GitHub MCP server is not configured; no GitHub credentials are present in this project configuration.

## Next milestone

Implement the smallest SDK v2 compatibility spike in an isolated test module: pin the exact v2 release and its lockfile, instantiate the current Streamable HTTP client with explicit egress controls, and add negotiation/tool-list contract tests before changing the production registry.
