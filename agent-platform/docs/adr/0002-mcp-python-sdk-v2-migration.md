# ADR-0002: Move the MCP host from Python SDK v1 to v2

- Status: Accepted for staged migration; implementation not yet started
- Date: 2027-01-01
- Scope: `agent-platform` MCP transport adapters and their compatibility tests

## Context

The current product pins `mcp==1.30.1` in `pyproject.toml`. The README's original reason for retaining v1 was its same-origin redirect behavior. The official Python SDK now has a stable v2 line: v2 implements the MCP 2026-07-28 protocol revision, negotiates earlier protocol revisions, and documents same-origin redirect restrictions for HTTP clients. The latest release visible during this decision is v2.4.1 (2026-12-21).

This is a material compatibility change, not a safe dependency-only bump. v2 changes the client API and protocol behavior (including removal of the older session/handshake model for 2026-07-28), and v1 is now a maintenance-only line. The current repository also has a separately authored experimental stateless HTTP adapter; it must not be treated as production-equivalent to the SDK implementation.

## Alternatives considered

1. **Remain on v1 indefinitely.** Lowest immediate migration risk, but limits future protocol support to the 2025-11-25 line and relies on a maintenance-only SDK.
2. **Upgrade the whole host directly to v2 in one change.** Best long-term alignment, but high regression risk across stdio, Streamable HTTP, lifecycle, OAuth and cancellation without first building a transport contract suite.
3. **Keep v1 and v2 adapters side by side indefinitely.** Offers a gradual transition, but doubles lifecycle/security surface and risks divergent authorization behavior.

## Decision

Adopt option 2 as the target, delivered as staged, reviewable slices. Do not perform a blind version bump. Keep the current v1 implementation as the baseline until the v2 adapter passes the same host-owned security and lifecycle contracts. Do not add a permanent dual-major compatibility layer.

The shared application boundary remains authoritative: tool schemas are untrusted; operator grants and risk labels are external to the model; consequential calls require argument- and operator-bound approval; secrets must not enter prompts or logs. SDK migration must not weaken these invariants.

## Required migration gates

1. Pin an exact v2 release (initial candidate: `mcp==2.4.1`) and generate/update the transitive lockfile.
2. Add adapter contract tests for stdio and Streamable HTTP: discovery, schema validation, tool result association, timeout, cancellation, disconnect/reconnect, malformed output and bounded response handling.
3. Verify protocol negotiation for 2026-07-28 and a supported earlier revision using official SDK behavior; document which revisions are tested.
4. Test OAuth/credential references and prove credentials are absent from serialized traces, exception text and model-visible tool results.
5. Route all calls through the existing invocation/approval gate. SDK-native annotations must never grant permissions.
6. Run the full local quality gate and a clean-install smoke test before removing the v1 adapter.
7. Remove the experimental custom stateless HTTP path only after parity tests show that required behavior is covered by the SDK; otherwise keep it explicitly experimental and isolated.

## Known scope limits

The official v2 SDK's published roadmap lists the MCP Tasks extension and DPoP-bound access tokens as not implemented. Do not advertise those capabilities as supported. OAuth and Streamable HTTP support in the SDK do not, by themselves, constitute an application-level secret vault or authenticated approval UI.

## Evidence

- Official SDK releases: https://github.com/modelcontextprotocol/python-sdk/releases
- Official Python SDK v2 documentation: https://py.sdk.modelcontextprotocol.io/
- v2 migration overview: https://py.sdk.modelcontextprotocol.io/whats-new/
- SDK roadmap and known gaps: https://github.com/modelcontextprotocol/python-sdk/blob/main/ROADMAP.md

## Consequences

The immediate next coding milestone is a v2 transport adapter contract suite, followed by the smallest v2 stdio vertical slice. Until those gates pass, the repository remains on the pinned v1 dependency and must describe v2 support as planned rather than implemented.
