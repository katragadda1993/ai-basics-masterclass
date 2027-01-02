# Local Agent Platform — security core

This folder contains the standalone product implementation. The current deliverable is an **early MCP security-core slice**, not a complete installable application.

## Current implementation

- Typed Python package and pinned direct dependencies.
- MCP stdio subprocess adapter using the official Python SDK v1.
- MCP Streamable HTTP adapter using the maintained SDK v1 client transport (legacy session protocol).
- Experimental isolated MCP 2026-07-28 stateless HTTP adapter; see transport limitations below.
- New isolated MCP SDK v2 stdio adapter in `agent_platform.mcp.sdk_v2_stdio`. It uses the v2 `Client(StdioServerParameters(...))` API, bounded tool-list pagination (page and item caps, repeated-cursor rejection), finite timeout validation and strict UTF-8 handling and an explicit per-server environment allowlist. It is **not enabled by the default registry** and the project dependency remains pinned to v1 until the migration gates pass.
- New fake-client contract tests in `tests/test_mcp_sdk_v2_stdio.py` cover pagination bounds and repeated-cursor rejection, timeout validation, schema preservation, tool invocation, lifecycle cleanup, closed-connection rejection, command allowlisting, workspace scope and explicit environment handling.
- Transport-neutral connection/lifecycle protocols and a policy-enforcing application-owned factory boundary.
- Deterministic tool catalog with operator-owned risk labels.
- Durable, operator- and argument-bound approvals with catalog fingerprint invalidation.
- Provider capability probes, sanitized diagnostic traces, mock provider and local Ollama adapter.

## MCP SDK v2 spike

The v2 stdio adapter is an isolated vertical slice. It deliberately does not change `pyproject.toml` or the default registry. The official v2 SDK owns negotiation and subprocess lifecycle; the adapter does not implement a second handshake. It passes no inherited host environment, only explicit server-scoped variables, and retains the existing workspace and executable allowlists.

The v2 dependency must be installed before using this adapter:

```bash
python -m pip install "mcp==2.4.1"
```

Focused contract tests:

```bash
pytest -q tests/test_mcp_sdk_v2_stdio.py
```

These tests have been authored but **not executed in the GitHub connector environment**. The production dependency is still `mcp==1.30.1`; the command above is for an isolated v2 test environment and is not a supported project-wide upgrade procedure. The next gate is to run these tests against an actual v2 installation, then add real stdio fixture coverage before integrating the adapter into the registry.

## Install and run focused tests

Requires Python 3.11+ and pip.

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
pytest -q
```

Windows activation: `.venv\\Scripts\\activate`.

The credential-free GitHub-shaped fixture is local-only; it is **not** the official GitHub MCP server and does not configure GitHub access.

## Security boundary

MCP tool annotations and descriptions are untrusted metadata. The host never grants access from those fields. An operator must classify each tool using `CatalogCache.update(..., risk_overrides=...)`; tools default to `write`. Grants are exact to operator, server ID, tool name and risk. Write calls require fresh, single-use approval bound to the exact arguments and catalog fingerprint. All consequential calls require an audit sink and fail closed if mandatory pre-dispatch audit writes fail.

The stdio adapters use explicit executable allowlists and workspace scoping. The SDK v2 spike does not inherit host environment variables. Secrets must be supplied only through explicitly granted per-server secret references; never pass host credentials wholesale.

## Known limitations

- No complete web UI, task engine, authenticated approval inbox, Docker deployment, VS Code extension or native execution sandbox.
- The official v2 adapter is currently an isolated stdio spike. No default v2 registry factory, v2 Streamable HTTP adapter integration, OAuth lifecycle, resource/prompt UI, progress subscriptions or end-to-end v2 security test has been completed.
- The project still pins MCP SDK v1.30.1. The v2 spike must not be described as active production support.
- No secure OS keychain integration or authenticated approval operator UI.
- A generated transitive lockfile, SBOM, dependency vulnerability scan and clean-install/upgrade test remain outstanding.
- Python tests, type checks, lint, Docker smoke tests and provider live tests have not been run in this connector environment. Run the commands above in a local checkout before relying on the package.
- GitHub MCP credentials/server are not configured by this repository work.

No hosted CI configuration is added.

### Real SDK v2 stdio subprocess integration test

A real subprocess fixture now complements the fake-client contract tests:

- Fixture: `tests/fixtures/mcp_v2_stdio_server.py`
- Test: `tests/test_mcp_sdk_v2_stdio_integration.py`
- Exercises SDK v2 client startup, real stdio protocol discovery, generated input schema, tool invocation and subprocess cleanup through the adapter.
- The test skips when the installed SDK does not expose the v2 `Client` and `StdioServerParameters` API; it does not silently treat an SDK v1 run as v2 coverage.

Run it in an isolated environment (do not replace the project's v1 dependency):

```bash
python -m venv .venv-mcp-v2
. .venv-mcp-v2/bin/activate
python -m pip install -e '.[dev]'
python -m pip install 'mcp==2.4.1'
pytest -q tests/test_mcp_sdk_v2_stdio.py tests/test_mcp_sdk_v2_stdio_integration.py
```

On Windows, activate with `.venv-mcp-v2\\Scripts\\activate`. This environment deliberately installs SDK v2 after the editable package so the adapter imports the v2 API while the repository manifest remains unchanged. The integration test has been added but has not yet been executed in this repository connector session.

## Next release gate

Run `pytest -q tests/test_mcp_sdk_v2_stdio.py` in an isolated environment with `mcp==2.4.1`, then add a real local stdio fixture and test tool discovery/call/timeout/cancellation. Only after those pass should the v2 adapter be wired into the registry. Keep all tool authorization, approval and audit checks in the host-owned invocation gate.


### SDK v2 catalog resource limits

The isolated v2 stdio adapter caps discovery at 100 pages and 5,000 tools by default. Repeated or malformed cursors fail closed, and callers may configure tighter limits. Timeout values must be finite, positive numbers (booleans, NaN and infinity are rejected). These limits prevent a faulty or malicious MCP server from causing unbounded catalog discovery. The default registry remains on SDK v1 until real v2 transport and approval-boundary integration tests pass.

### SDK v2 tool invocation input bounds

The experimental stdio adapter now validates tool names and requires arguments to be finite, acyclic JSON objects. It rejects malformed values and requests larger than 1 MiB before sending them to an MCP subprocess. This is a transport-level resource limit; the host-owned invocation gate must still validate each argument object against the discovered tool schema and enforce operator grants and approvals.


### SDK v2 server environment bounds

The isolated v2 stdio adapter accepts only explicitly supplied per-server environment variables. It now validates environment names, rejects NUL-containing values, caps each value at 8 KiB, caps the number of entries at 64, and caps the combined UTF-8 key/value payload at 64 KiB. This is a resource-control boundary, not a secret vault: callers must still source values from an approved secret reference and must never place them in prompts, audit payloads, or logs.


### MCP reconnect total deadline

The default registry reconnect policy now bounds the complete recovery operation with
`total_timeout_seconds` (default 60 seconds; accepted range is greater than 0 and
at most 300 seconds). The deadline covers connection startup, protocol negotiation,
tool discovery, retry delays, and retries. It is separate from the per-transport
request timeout and the maximum individual backoff delay.

Example:

```python
await registry.reconnect(
    "workspace-tools",
    max_attempts=4,
    base_delay=0.25,
    max_delay=2.0,
    total_timeout_seconds=20.0,
)
```

If the overall deadline expires during connection startup or discovery, cancellation
propagates into the connection manager and the registry marks that connection failed;
the stale tool catalog is invalidated. Tool calls are never replayed. This is an
application-level recovery bound, not proof that every third-party subprocess or
remote server terminates immediately after cancellation.

Regression coverage has been added for deadline expiry during startup and for
rejecting an invalid deadline before disconnecting an already healthy connection.
These tests are committed but have not been executed in the GitHub connector
environment; run `pytest -q tests/test_mcp_registry_retry_policy.py` locally.


### Caller cancellation and recovery regression

The real SDK v2 stdio integration suite also covers caller-initiated cancellation:
it cancels an in-flight fixture request, verifies cancellation propagates, closes
the connection, then opens a fresh connection and performs a separate tool call.
The fixture writes a start marker from inside the tool before the test cancels it;
this avoids a timing-only false positive where cancellation could happen before
server-side execution begins. The interrupted request is not replayed. This test
is authored but has not yet been executed in a local SDK v2 environment.


### MCP SDK v2 Streamable HTTP adapter (isolated)

An opt-in adapter is available at `agent_platform.mcp.sdk_v2_http.MCPv2HTTPConnection`.
It uses the official SDK v2 `Client(endpoint)` Streamable HTTP path, bounds
connection/discovery/invocation deadlines and catalog pagination, rejects malformed
or oversized arguments, and requires an explicit endpoint hostname allowlist.
It does not bypass the application-owned schema, grant, approval or audit gate.

Focused fake-client tests:

```bash
pytest -q tests/test_mcp_sdk_v2_http.py
```

The adapter is not wired into the default registry. Fake-client tests do not prove
wire compatibility, remote OAuth, server disconnect/reconnect, or approval-boundary
behavior. Those remain integration gates. Private/local endpoints must be explicitly
allowlisted; deployments should additionally enforce outbound network policy at the
process/container boundary to defend against DNS rebinding and changes after
configuration validation.
