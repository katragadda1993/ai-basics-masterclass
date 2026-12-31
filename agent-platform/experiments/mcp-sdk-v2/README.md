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

The direct SDK pin is `mcp==2.4.1`. Install the isolated test extra with `uv sync --extra dev`. SDK v2 uses `httpx2`, not the v1 `httpx` transport types. Do not pass an `httpx.AsyncClient` into this SDK.

Run the offline contract tests with `uv run pytest -q`. They cover finite timeout bounds, deterministic catalog identity, duplicate-name rejection, output-schema-sensitive fingerprints, malformed output-schema rejection, and valid input/output schema pairs; they do not require a live MCP server.

## Run

Read-only Streamable HTTP discovery:

```bash
uv run python probe.py --endpoint http://127.0.0.1:8000/mcp
```

Read-only stdio discovery:

```bash
uv run python probe.py --command uv --arg run --arg mcp-server-everything
```

The probe negotiates through the SDK's `Client`, lists tools and the
resources/prompts advertised by the server, validates every advertised tool
input schema and (when present) output schema as JSON Schema Draft 2020-12,
and prints a deterministic schema fingerprint. Fingerprinting fails closed on
non-finite numbers, non-string object keys, empty tool names and duplicate tool
names rather than silently coercing ambiguous values into cache identity.
Invalid-schema diagnostics
identify the tool and schema direction but never echo schema contents.
It never invokes a tool. Tool descriptions and endpoint credentials are never
printed. Exception messages are suppressed because they can contain sensitive
endpoint details.

Exit codes: 0 success, 1 connection/protocol failure, 2 invalid CLI input,
3 timeout, 4 one or more invalid tool schemas.

## Security boundary

- Run only against a server you intentionally trust.
- Stdio launches a subprocess with the SDK's environment allow-list; add no
  secrets to command arguments.
- Remote endpoints still require an enforced egress policy. A hostname
  allowlist alone is not DNS-rebinding protection.
- This probe does not implement OAuth, write grants, approval tickets,
  cancellation of individual tool calls, or production reconnect policy.

## Acceptance criteria for the experiment

- Negotiates the server protocol and records the negotiated version.
- Lists tool/resource/prompt catalogs without invoking tools.
- Rejects invalid JSON Schemas with a non-zero exit code.
- Produces a stable fingerprint for the same normalized tool catalog.
- Fails closed on timeout or transport errors without printing exception text.

This experiment is not evidence that the production host has migrated or that
any configured GitHub server is connected.

## In-memory integration contract tests

The separate `test_inmemory_servers.py` module uses the SDK v2 `Client`
against two in-process `MCPServer` instances: a generic local fixture and a
GitHub-shaped read-only fixture. It checks discovery, generated argument
schemas, successful read calls, wrong-type arguments and unknown-tool
rejection. It makes no network requests and uses no GitHub credentials.
The GitHub-shaped fixture is not the official GitHub MCP server.

The integration suite also includes a low-level `Server` fixture that returns three pages from `tools/list` with opaque cursors. It verifies that the v2 `Client` receives each cursor unchanged and that the collector returns all tools in order. The fixture deliberately uses the low-level server because `MCPServer` returns all registered tools in a single page.


Run from this directory after `uv sync --extra dev`:

```bash
uv run pytest -q test_probe.py test_inmemory_servers.py
```

These tests cover the SDK's in-memory protocol boundary only. They do not
verify the product's host-side grants, approval tickets, transport reconnect,
pagination across multiple pages, OAuth, or remote GitHub access.


## Bounded catalog pagination

The read-only probe now drains paginated tool, resource and prompt catalogs instead of silently inspecting only page one. It passes opaque cursors back unchanged, accumulates the final page before stopping, rejects malformed cursors/collections and repeated cursors, and enforces a default maximum of 100 pages and 10,000 items per catalog. The existing overall probe timeout bounds the complete operation. Unit regressions cover cursor preservation, repeated cursors, page/item exhaustion and malformed responses. Runtime execution remains pending until the isolated environment is available.


## Real stdio subprocess transport contract

The v2 suite now includes `test_stdio_transport.py`. Unlike the in-memory
fixtures above, these tests launch an actual Python child process using the
SDK's `StdioServerParameters` and exercise JSON-RPC over the child's stdin
and stdout. They cover tool discovery and schema shape, a read-only echo call,
cancellation propagation for a long-running tool, and clean relaunch after
context-manager exit.

Run from this directory:

```bash
uv sync --extra dev
uv run pytest -q test_probe.py test_inmemory_servers.py test_stdio_transport.py
```

The subprocess fixture is local and credential-free. The cancellation test
proves that cancellation reaches the SDK client/stdio request boundary; it
does not prove every third-party server stops its underlying external work.
Production remains on MCP SDK v1.30.1 until real transport, OAuth, approval,
and compatibility gates are satisfied.
