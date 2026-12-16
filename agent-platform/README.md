# Agent Platform

A standalone, local-first agentic software product, separate from the AI learning curriculum.

> **Status: early runnable vertical slice, not production-ready.** The current release provides a browser UI, persistent task history and real Ollama chat. It does not yet provide autonomous tool use, repository edits, connected MCP transports or multi-agent orchestration.

## What works now

- Web UI at `/` for selecting an installed local model, submitting a prompt and viewing task history.
- Ollama model discovery via `GET /v1/models`; local chat via `POST /v1/tasks`.
- SQLite persistence for successful and failed tasks; history via `GET /v1/tasks` and `GET /v1/tasks/{task_id}`.
- Loopback-only Ollama URL validation, redirects disabled, environment proxy use disabled and bounded HTTP timeouts.
- Local-only privacy mode by default; no cloud provider or fallback.
- Official MCP Python SDK 2.x transport adapter with stdio and Streamable HTTP support, bounded pagination, one end-to-end deadline per discovery operation, command/workspace/host allowlists. It is not yet wired into the web settings UI or server registry.
- Opaque, argument-bound, single-use approval tickets; optional SQLite ledger supports restart-safe, cross-process atomic consumption.
- MCP configuration page at `/mcp` for stdio/Streamable HTTP profiles, environment-variable references and inert tool allowlist metadata. It does not connect servers or grant permissions.

## Quick start

Python 3.11+:

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
```

Install and start [Ollama](https://ollama.com/), then pull a model:

```bash
ollama pull qwen2.5:7b
uvicorn agent_platform.api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. Choose a model actually listed by the local Ollama server. Select a smaller model if resources are constrained.



## Local model capability inspection

With Ollama running and a model already installed, inspect its metadata without
sending a prompt:

```bash
curl --fail-with-body http://127.0.0.1:8000/v1/models/qwen2.5%3A7b/capabilities
```

The endpoint first checks that the exact model identifier appears in the local
Ollama model list, then calls Ollama `/api/show` and maps metadata into the
provider-neutral capability contract. Unknown features remain unknown; metadata
does not prove end-to-end tool-call or streaming behavior. This is a local,
side-effect-free metadata probe, not a general provider compatibility test.
```


## MCP protocol compatibility

The MCP adapter uses the official Python SDK 2.x with automatic negotiation for the 2026-07-28 protocol and legacy 2025-11-25 handshake servers. See [protocol compatibility and security invariants](docs/MCP_PROTOCOL_COMPATIBILITY.md) and [ADR-0004](docs/adr/0004-mcp-protocol-negotiation.md). The product has not configured a GitHub MCP server or credentials. Effective grants and authenticated approval UX are still incomplete; no browser-facing tool invocation endpoint is exposed.

## API example

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/v1/models
curl -X POST http://127.0.0.1:8000/v1/tasks \
  -H 'content-type: application/json' \
  -d '{"model":"qwen2.5:7b","prompt":"Explain durable job queue tradeoffs."}'
curl http://127.0.0.1:8000/v1/tasks
```

## Quality gates

The MCP registry input-validation regressions can be run independently:

```bash
pytest tests/test_mcp_registry_validation.py -v
```


```bash
python -m pytest
ruff check .
ruff format --check .
mypy src
```

No hosted CI checks are configured or enabled. A GitHub write is not evidence that tests passed.

## Capability status

| Capability | Status |
|---|---|
| Standalone folder, web UI, Ollama chat and SQLite history | Implemented |
| Loopback-only model boundary | Implemented; independent review pending |
| MCP local grants, schema validation, deterministic catalog and invocation gate | Implemented as transport-independent primitives |
| MCP opaque one-time approval tickets | Implemented; in-memory default or injected SQLite durable ledger |
| Redacted approval review semantic validation | Implemented; focused tests committed, execution pending |
| MCP stdio/Streamable HTTP SDK adapter | Implemented; runtime verification pending |
| FastAPI-owned MCP manager and loopback lifecycle API | Implemented; API tests committed but not executed |
| Provider tool-call normalization and ID association contract | Implemented; tests committed, execution pending |\n| Bounded diagnostic trace schema and inline-secret redaction | Implemented; regression tests committed, execution pending |\n| Bounded Chat-Completions-style streaming delta assembler | Implemented; focused tests committed, execution pending |\n| Persistent approvals, audit UI, progress/cancel/reconnect/pagination | Planned |
| Repository-aware coding workflow and sandbox | Planned |
| VS Code extension and CLI | Planned |
| Docker sandbox/native execution profiles | Planned |
| Research/data/browser/business workflows | Planned |
| Fixed benchmark specifications | Implemented; execution pending | [benchmarks/](benchmarks/README.md); no runner or baseline scores yet |

## MCP lifecycle operations

The application owns one MCP manager for its FastAPI lifespan. The loopback-only lifecycle API exposes:

- GET /v1/mcp/lifecycle/status
- POST /v1/mcp/lifecycle/servers/{name}/start
- POST /v1/mcp/lifecycle/servers/{name}/stop
- POST /v1/mcp/lifecycle/reconcile

Configuration remains inert until an operator explicitly starts a server or calls reconcile. Child processes and remote hosts are denied by default. Set APP_MCP_ALLOWED_COMMANDS to exact executable paths and APP_MCP_ALLOWED_HTTP_HOSTS to exact HTTPS hostnames only after reviewing each server. Empty allowlists permit no MCP startup. Lifecycle routes do not expose tool invocation; this is not a completed grant-management UI or OAuth flow.

Check status:

```bash
curl http://127.0.0.1:8000/v1/mcp/lifecycle/status
```

Start a previously configured server only after reviewing its command, arguments, environment references and permissions:

```bash
curl -X POST http://127.0.0.1:8000/v1/mcp/lifecycle/servers/local-tools/start
```

## Security boundary

The current app sends submitted prompts only to configured loopback Ollama. It does not execute shell commands, inspect arbitrary files, call MCP servers or perform external side effects. Keep it bound to localhost; do not expose it without authentication, authorization, CSRF review and hardened deployment controls.

An MCP approval ticket is random, bound to the exact server/tool/arguments, expires after five minutes by default (configurable within a bounded range), and is consumed once before dispatch. The default in-memory mode coordinates only one process. An optional `SQLiteApprovalStore` stores only SHA-256 ticket hashes and uses `BEGIN IMMEDIATE` transactions for cross-process single-use consumption; inject it into `MCPHost` with a shared local database path to retain pending approvals across restart. The host delegates issuance and atomic consumption to the injected store. Regression tests cover restart survival, cross-host concurrent consumption, exact-argument binding, hash-only storage, file permissions and pre-dispatch schema validation; they still require execution in a Python environment. If a remote call fails ambiguously, inspect remote state and request fresh approval; automatic retry is intentionally absent.

See [MCP settings UI](docs/MCP_SETTINGS_UI.md), [docs/SECURITY.md](docs/SECURITY.md), [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md), [docs/MCP_POLICY.md](docs/MCP_POLICY.md) and [STATUS.md](STATUS.md).

## Architecture trade-off

Three transport patterns were compared: bespoke JSON-RPC (lowest dependency cost but protocol drift risk), a third-party generic HTTP wrapper (less lifecycle coverage), and the official MCP SDK (selected for protocol negotiation, standard transports and pagination). For execution isolation, unrestricted subprocess launch was rejected in favor of explicit executable and workspace allowlists. For approvals, process-local tickets remain the development default while the injected SQLite ledger supplies durable single-use semantics. DNS rebinding still requires an egress proxy or IP pinning.

## Next milestones

1. Durable task worker, cancellation, idempotency and task event stream.
2. SDK-backed MCP client and mock server with persistent one-time approvals.
3. Repository-scoped read tools, then sandboxed write/test workflow.
4. VS Code extension, CLI, Docker execution and benchmark suite.
5. Additional providers/workflows after compatibility and security testing.

License follows repository MIT; dependencies retain their own licenses.

## MCP SDK input-boundary regression coverage

The SDK transport adapter now repeats validation even when called without the declarative registry: it rejects malformed/out-of-range ports, URL query strings, endpoint whitespace/control characters, CR/LF in process arguments and argument vectors larger than 32 KiB. Run the focused tests with:

```bash
pytest tests/test_mcp_sdk_client.py tests/test_mcp_registry_validation.py -v
```

These tests are committed but have not been executed in this environment. The pagination regression coverage also verifies that caller cancellation interrupts an in-flight page and does not request subsequent pages. Host allowlisting still does not pin DNS resolution; use an egress policy/proxy before connecting untrusted remote endpoints.

## Durable MCP approval store (new, verification pending)

```python
from agent_platform.mcp.approval_store import SQLiteApprovalStore
from agent_platform.mcp.catalog import CatalogCache
from agent_platform.mcp.host import MCPHost

catalog = CatalogCache()
# Populate catalog from the connected server's validated tools first.
host = MCPHost(catalog, approval_store=SQLiteApprovalStore("./data/approvals.sqlite3"))
```

The ledger persists only ticket hashes, exact request digests and expiry timestamps. It atomically consumes a ticket before tool dispatch. Keep the SQLite file on a private local filesystem with restrictive permissions and back it up with the task database. Do not share it over an untrusted network filesystem. A remote timeout remains ambiguous and must not trigger automatic replay.


## Approval-ledger wiring (2026-12-10)

`MCPHost` accepts an optional `ApprovalStore`. Use `SQLiteApprovalStore` for durable, cross-process single-use tickets; omitting it intentionally retains the process-local development ledger. The ledger stores only ticket hashes and request digests. The host consumes approval before dispatch and never retries a potentially committed remote write automatically. The tests are committed but have not been executed in this environment.


## MCP SDK transport adapter

See [MCP transport setup and security limits](docs/MCP_TRANSPORTS.md). The adapter supports SDK 2.x stdio and Streamable HTTP connections, bounded paginated discovery of tools/resources/prompts, and per-operation deadlines. Local stdio commands must be explicitly allowlisted and run inside a configured workspace root. Remote HTTPS hosts must be explicitly allowlisted; plain HTTP is restricted to loopback. OAuth, secrets-vault integration, UI-managed configuration, progress notifications and explicit cancellation propagation remain unimplemented. The adapter has focused security-boundary tests, but no runtime test result is claimed until they are executed.


## Local MCP integration fixture

A credential-free stdio server and integration test now live under
tests/fixtures/mock_mcp_server.py and tests/test_mcp_stdio_integration.py.
After installing development dependencies, run:

    pytest tests/test_mcp_stdio_integration.py -v

The tests exercise a real SDK-launched subprocess, discover its tool/resource/
prompt, call the tool, and verify a one-second client deadline against a deliberately
slow tool. They have been committed but were not executed in this automation
environment. A client timeout does not prove the remote process stopped; ambiguous
writes must not be replayed automatically. This is not yet the complete two-server MCP acceptance
suite; the product-side GitHub MCP connection and settings UI remain planned.


## MCP server configuration API (new; runtime verification pending)

The loopback-only configuration endpoints are documented in
[docs/MCP_CONFIGURATION_API.md](docs/MCP_CONFIGURATION_API.md). They allow
listing, saving and removing declarative server entries. A successful save does
**not** connect or launch a server and does not grant tool permissions. Secret
values are not accepted; entries may reference environment variable names only.
The direct peer address must be loopback. Do not expose these routes through a
public reverse proxy. API tests are committed but have not been run in this
environment.


## MCP settings page (new; runtime verification pending)

Start the backend and open `http://127.0.0.1:8000/mcp`. The page calls the loopback-only configuration API to add, list and remove declarative profiles. Its enabled flag and allowed-tool list are metadata only: the page cannot start processes, connect to endpoints, resolve secrets or create effective tool grants. The form accepts environment-variable references, never credential values. See [docs/MCP_SETTINGS_UI.md](docs/MCP_SETTINGS_UI.md). No live MCP connection is implied.


## MCP catalog resource limits

Untrusted server catalogs are bounded before caching. Defaults are 512 tools per server, 4 MB aggregate canonical metadata, 256 KB per tool, 16,000 description characters, 32 schema nesting levels and 10,000 schema nodes. The schema depth/node preflight is iterative and runs before canonicalization and JSON Schema validation. Rejected updates leave the last valid snapshot unchanged. These are defensive input budgets, not a substitute for fuzzing or process-level resource isolation.

The focused regression suite is `pytest tests/test_mcp_catalog_limits.py -v`; it is committed but has not been executed in the connector-only environment for this change.


## MCP invocation argument integrity

Before validation, policy evaluation and approval, the host snapshots caller arguments through strict JSON serialization. The same stable snapshot is used for approval binding and transport dispatch. This prevents a concurrent caller from changing nested arguments while the approval await is in progress. Non-JSON values and non-finite numbers are rejected before any tool call. This does not provide remote idempotency: after an ambiguous timeout, inspect remote state and request fresh approval rather than replaying a write.


## GitHub MCP operator guide

A step-by-step guide for configuring the official GitHub MCP Server through a local stdio profile is available at [docs/integrations/github-mcp.md](docs/integrations/github-mcp.md). It documents environment-variable secret references, Docker executable allowlisting, least-privilege setup and current limitations. The guide does not imply that GitHub credentials or a live connection are configured.



## MCP invocation cancellation regression (2026-12-12)

A manager-level regression test now cancels an active tool invocation and checks
that cancellation propagates to the transport, the connection remains registered,
and the per-server generation lease is released for catalog refresh and a later
invocation. Run it with:

    pytest tests/test_mcp_manager.py::test_cancelled_invocation_releases_generation_lease_and_keeps_connection -v

This test is committed; it was not executed in the repository connector environment.
Cancellation is cooperative: the transport must respond to task cancellation.
A server that ignores cancellation may still require process-level termination
and recovery, which is not yet guaranteed by the manager.


## MCP shutdown cancellation regression (2026-12-12)

The manager test suite also covers cancellation while a transport is closing.
If cancellation interrupts `__aexit__`, the manager retains the connection handle,
reports a sanitized `CancelledError` state, and permits a later cleanup retry.
This avoids losing the only reference to a subprocess/session that may still be
alive. Run both lifecycle cancellation regressions with:

```bash
pytest tests/test_mcp_manager.py -k 'cancelled_invocation or cancelled_shutdown' -v
```

The test is committed but has not been executed in this environment. A second
cleanup attempt is an operator action; the manager does not silently restart or
replay tools after interrupted shutdown.


## Model capability contract (new; runtime verification pending)

A provider-neutral, typed capability record now distinguishes observed, declared, unknown and unsupported features. It covers protocol family, context/output limits, Chat Completions, Responses API, tool calling, parallel calls, structured output, streaming, reasoning controls, cancellation and token accounting. The Ollama metadata mapper reads `/api/show` without assuming that metadata proves end-to-end protocol behavior.

See [MODEL_CAPABILITIES.md](docs/MODEL_CAPABILITIES.md). Focused tests:

```bash
pytest tests/test_model_capabilities.py -v
```

The current app still calls the Ollama-specific adapter; this addition is a capability contract, not yet a multi-provider gateway. The tests are committed but have not been executed in this environment.


## Provider protocol and diagnostics foundations

The model layer now includes a strict Chat-Completions-shaped response normalizer
that rejects malformed/truncated tool arguments, duplicate call IDs, invalid
finish reasons and mismatched tool-result associations. This is a shared parsing
contract, not a claim that any configured endpoint implements that API. See
[provider contract tests](docs/PROVIDER_CONTRACT_TESTS.md).

A bounded diagnostic trace schema classifies failure stages and redacts
secret-like metadata. Do not pass raw prompts, files or tool output to it.
Persistence and task-runner integration are not yet implemented. See
[diagnostic trace schema](docs/DIAGNOSTIC_TRACES.md).

Focused tests:

```bash
pytest tests/test_model_protocol_contract.py tests/test_model_diagnostics.py -v
```

The tests are committed but have not been executed in this connector-only
environment. No provider capability or runtime test pass is claimed.


## Diagnostic redaction regression (2026-12-13)

A review found over-escaped regular expressions in the trace redactor. Bearer-token and inline key/value patterns now use the intended whitespace matching and capture-group replacement. Regression cases cover token, password, API-key and bearer forms. The change and tests are committed, but **have not been executed** in this connector-only environment. Treat traces as potentially sensitive: do not attach raw prompts, files or tool outputs. See `STATUS.md` for the quality-gate record and limitations.


## Provider diagnostics contract

The versioned trace schema and model-capability evidence policy are documented in [docs/provider-capability-contract.md](docs/provider-capability-contract.md) and [schemas/diagnostic-trace-v1.schema.json](schemas/diagnostic-trace-v1.schema.json). These define the intended sanitized telemetry contract; runtime trace emission and provider contract tests remain pending.


## Reproducible evaluation assets (2026-12-15)

The first versioned benchmark specifications are now stored under `evals/`:

- `evals/datasets/general-coding-10.json`: ten domain-neutral repository tasks.
- `evals/datasets/linux-kernel-driver-10.json`: ten kernel/driver task definitions pinned to Linux stable v6.12.122, commit `d55bde4653692400e0cbb40c5400b295da34bf82` (2026-12-14).
- `evals/schemas/diagnostic-trace.schema.json`: bounded, sanitized trace contract with failure taxonomy.
- `evals/README.md`: scoring, repeatability rules, orchestration alternatives and adversarial/recovery test plan.

These are task specifications and schemas, **not executed benchmark results**. Runnable fixtures, gold patches, trace emission/persistence and provider contract test execution remain open. The benchmark deliberately separates model-only comparisons from harness comparisons and does not claim Cursor parity or model superiority.


## Current MCP specification adoption (2026-12-16)

The current public MCP revision is `2026-07-28`. The SDK adapter remains the protocol boundary; do not infer full stateless Streamable HTTP conformance from the dependency major version alone. The implementation target, legacy compatibility expectations, cache rules, deprecations and required runtime tests are recorded in [MCP 2026 spec adoption notes](docs/MCP_2026_SPEC_ADOPTION.md). Modern HTTP stateless behavior and legacy handshake behavior are both marked runtime-verification-pending until tests run against the exact locked SDK. OAuth and effective authenticated tool grants remain incomplete.

## MCP invocation argument limits

The unified MCP host now bounds serialized caller arguments before schema validation, approval-ticket creation or transport dispatch. The default is 256,000 UTF-8 bytes per invocation; configure `max_argument_bytes` when constructing `MCPHost`. Oversized and non-JSON payloads fail closed, and no tool call is made. This is an application-layer request bound; transport/server limits and per-tool schema constraints still apply.


## GitHub-shaped MCP contract fixture

A second credential-free official-SDK stdio fixture now models a small GitHub repository/issues surface. It exposes repository metadata and issue listing as read operations plus a create-issue tool for future host-policy tests. It does not contact GitHub, use credentials, or imply that a real GitHub MCP server is connected.

Run the two stdio integration fixtures together from a clean development install:

```bash
pytest tests/test_mcp_stdio_integration.py tests/test_mcp_github_contract_fixture.py -v
```

These tests are committed but have not been executed in the connector-only environment. The second fixture currently tests discovery and read-only calls; approval/denial of its write-shaped tool is a separate pending host-policy test.
