# MCP SDK release reconciliation — 2026-12-23

## Verified upstream state

The official Python SDK release page currently lists **v2.4.1**, released 2026-12-21, as the latest stable release. It lists **v1.30.0** as the latest displayed v1 maintenance release. The official v1 line is maintenance-only; v2 is the current feature line.

Sources checked 2026-12-23:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/
- https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/get-started/installation.md

## Repository reconciliation

The repository `main` branch had a direct dependency pin of `mcp==1.30.1`, but its compatibility document already described `mcp==1.30.0` and the legacy adapter's protocol as `2025-11-25`. The official release history does not list v1.30.1. This change restores the verifiable v1 pin to 1.30.0 and adds regression tests so the dependency and compatibility contract cannot drift silently.

## Why not upgrade to v2.4.1 here?

The v2 SDK is a major API and protocol-era migration, not a safe dependency-only update. The official migration notes describe a new `Client` API, transport changes and the 2026-07-28 protocol revision. The existing adapter is explicitly built around v1 and the 2025-11-25 handshake. Keep the legacy adapter pinned to v1 while a separately tested v2 adapter is developed.

Alternatives considered:
1. Pin v2.4.1 immediately — rejected because it changes client/transport behavior without a migration suite.
2. Keep the unverified 1.30.1 pin — rejected because upstream release evidence does not support it.
3. Restore v1.30.0 and enforce consistency with regression tests — selected as the smallest safe correction.

## Verification boundary

GitHub source changes and read-back can be verified through the repository connector. This environment does not expose a checked-out Python runtime, so pytest, dependency resolution, lockfile generation, Ruff, mypy and MCP integration tests have **not** been run. This change is not evidence of a successful install or production readiness.

## Next gate

Create a clean Python 3.11+ environment, resolve the complete dependency graph into a committed lockfile, then run the focused release-pin tests and the MCP invocation/approval regression suite. Migrate to SDK v2 only in a separate vertical slice with protocol-version, redirect, OAuth, pagination, cancellation and reconnect contract tests.
