# MCP Python SDK v2 compatibility probe

This is an isolated experiment. It does not replace the product's SDK-v1
adapter or modify the production dependency graph.

## Install

From this directory, use a separate virtual environment and lock the exact
transitive dependency graph before running:

```bash
uv lock
uv sync --extra dev
```

The direct SDK pin is `mcp==2.4.1`. SDK v2 uses `httpx2`, not the v1
`httpx` transport types. Do not pass an `httpx.AsyncClient` into this SDK.

## Run

Read-only Streamable HTTP discovery:

```bash
uv run python probe.py --endpoint http://127.0.0.1:8000/mcp
```

Read-only stdio discovery:

```bash
uv run python probe.py --command uv --arg run --arg mcp-server-everything
```

The probe negotiates through the SDK's `Client`, lists tools/resources/prompts,
validates advertised input and output schemas as JSON Schema Draft 2020-12,
and prints a deterministic schema fingerprint. It never invokes a tool.
Descriptions, credentials and exception messages are not printed.

Exit codes: 0 success, 1 connection/protocol failure, 2 invalid CLI input,
3 timeout, 4 one or more invalid tool schemas.

## Security boundary

- Run only against a server you intentionally trust.
- Stdio launches a subprocess with the SDK's environment allow-list; add no
  secrets to command arguments.
- Remote endpoints require enforced egress policy. A hostname allowlist alone
  is not DNS-rebinding protection.
- This probe does not implement OAuth, write grants, approval tickets or a
  production reconnect policy.

## In-memory integration contracts

`test_inmemory_servers.py` exercises two in-process MCPServer instances: a
generic local fixture and a GitHub-shaped read-only fixture. It checks
discovery, generated argument schemas, successful read calls, wrong-type
arguments and unknown-tool rejection. It makes no network requests and uses
no GitHub credentials. The GitHub-shaped fixture is not the official GitHub
MCP server.

A low-level Server fixture returns three pages from `tools/list` with opaque
cursors. The collector verifies cursor preservation, ordering, repeated
cursor rejection, malformed responses, and configured page/item bounds.

## Real stdio subprocess contracts

`test_stdio_transport.py` launches a real Python child process using the
SDK's `StdioServerParameters`. It exercises:

- Tool discovery, input schema shape and a read-only echo invocation.
- Cancellation propagation for a long-running request.
- Clean client-context exit and subsequent subprocess relaunch.
- Abrupt child-process termination without an MCP response, followed by a
  fresh-client recovery call.
- Recovery after a cancelled request, without replaying the interrupted call.

The crash test accepts either a transport exception or an MCP error result,
but never accepts a successful result from the process that exited. Recovery
uses a new client and a new child process. It deliberately does not retry the
interrupted tool call: retrying an operation after an ambiguous transport
failure could duplicate an external side effect.

Run all offline and subprocess contracts from this directory:

```bash
uv sync --extra dev
uv run pytest -q test_probe.py test_inmemory_servers.py test_stdio_transport.py
```

The cancellation test proves propagation to the SDK client/stdio boundary; it
does not prove that every third-party server stops external work already
started. The crash/relaunch tests exercise a new subprocess, not a durable
production reconnect manager.

## Compatibility and release status

The official Python SDK v2 line is stable and supports protocol revision
`2026-07-28`; the v2 line is a breaking change from v1. The product's
production dependency remains pinned to MCP SDK v1.30.1. This isolated probe
is not evidence that the production host has migrated, that host-side grants
or approval tickets are enforced, or that any GitHub server is connected.

Before production migration, require the full product approval boundary,
OAuth/credential handling, remote transport policy, provider compatibility,
and runtime quality gates. Runtime execution of this isolated suite remains
unverified in the connector-only repository workflow.
