# Session 15 — MCP server lifecycle registry

Date: 2026-12-17

## Repository inspection

Inspected the latest default-branch commit history and current `agent-platform/` tree before editing. The existing MCP package contains a stdio client, schema-validated catalog, SQLite approval tickets, policy-aware host and dispatch boundary. There was no registry coordinating multiple server connection lifecycles. The previous status report also confirms no complete application runtime exists yet.

## Shipped

Added:
- `agent-platform/agent_platform/mcp/registry.py`
- `agent-platform/tests/test_mcp_registry.py`

The registry provides an in-process lifecycle boundary for multiple configured servers:
- unique server registration;
- explicit enabled/disabled state;
- per-server async locking to serialize connect/disconnect/disable;
- discovery on connect and catalog population using operator-owned risk overrides;
- idempotent connect while already connected;
- cleanup and FAILED state when connection or discovery fails;
- orderly disconnect and shutdown.

The connection factory is mandatory. This is intentional: the registry must not silently create an allowlist containing whatever command an untrusted configuration requested. The application layer must inject a factory enforcing its own executable and transport policy.

The registry is an in-memory lifecycle manager only. It does not yet persist configuration, reconnect automatically, support Streamable HTTP, OAuth, resources/prompts, pagination or UI configuration.

## Design decision

Compared:
1. Registry constructing MCP connections with a default permissive factory — rejected because it could turn a configured command into its own allowlist.
2. Registry directly owning SDK-specific transport constructors — rejected because it couples lifecycle to one SDK version and transport.
3. Mandatory injected connection factory with per-server lifecycle locks — selected. It keeps command/network policy outside the model and lets stdio/HTTP adapters share lifecycle management.

## Tests authored

`tests/test_mcp_registry.py` covers:
- discovery and catalog population;
- duplicate server ID rejection;
- disabled server connection denial;
- cleanup and FAILED state after discovery failure;
- disconnect on disable.

No Python runtime is exposed by the repository connector. Pytest, Ruff, mypy, dependency resolution, security scans and integration smoke tests were not run. No test pass count is claimed.

## Commits

- `d321f459b1d03116109b6a33dcff9fda617b89c7` add registry
- `b53e12ec3b3c64f00fe635b3dd12c6ea91a88646` add registry tests
- `a2fd512270a580641ebcad4f73278d71243674b8` require explicit connection factory
- `d5d5965e6832dbc67644da2485589bde7d2bc69b` update implementation matrix
- `84d95605f35276d73169b84b54c6e2085f5fccd9` add session report

The source and matrix were read back from GitHub; the test file was listed from the repository contents API. The session report itself was written successfully. No local execution or branch merge/push operation was performed beyond commits to the repository default branch.

## Current public SDK finding

The official MCP Python SDK's v2.2.0 release is listed on 2026-09-07. The v2 stable line speaks protocol revision 2026-07-28 and supports older clients via automatic discovery/fallback. The migration guide documents breaking client API changes, including the new high-level `Client`, transport changes and stricter schema validation. The project still pins `mcp==1.26.0`; an upgrade must therefore be a deliberate adapter migration with contract tests, not a blind dependency bump.

Sources:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/whats-new/
- https://py.sdk.modelcontextprotocol.io/migration/

## Verification

- GitHub commit history inspected: completed.
- Current MCP source and tests inspected: completed.
- New source/test paths fetched or listed from GitHub: completed.
- pytest/Ruff/mypy/security scans: not run.
- Runtime MCP server connection: not run.
- No production-readiness claim.

## Benchmark impact

No general coding or Linux kernel benchmark was executed. This slice enables a reusable multi-server runtime boundary but provides no measured model or workflow performance improvement.

## Remaining risks

- Registry state is in memory and lost on restart.
- No explicit supervisor/reconnect backoff or liveness probe.
- No remote transport/OAuth or secure secret references.
- Tool list pagination/resources/prompts/progress are not integrated.
- Catalog cache persistence and capability-change notifications are absent.
- The existing stdio adapter remains on MCP SDK v1.
- Per-server lock prevents concurrent lifecycle races inside one registry instance, but cross-process coordination is not provided.
- The full web application, model gateway, coding workflow, Docker packaging and VS Code extension remain incomplete.

## Next milestone

Add a transport-neutral connection protocol plus an official-SDK v2 compatibility adapter with legacy fallback. Keep the mandatory connection factory and the existing MCPHost approval boundary. Add a credential-free in-memory SDK test and a second local stdio fixture; only then evaluate Streamable HTTP. Do not claim GitHub MCP is connected: no GitHub MCP credentials/server have been configured.
