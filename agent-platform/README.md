# Local Agent Platform — security core

This folder contains the standalone product implementation. The current deliverable is an **early MCP security-core slice**, not a complete installable application.

## Current implementation

- Typed Python package and pinned direct dependencies.
- MCP stdio subprocess adapter using the official Python SDK.
- MCP Streamable HTTP adapter using the maintained SDK v1 client transport (legacy session protocol).\n- Experimental isolated MCP 2026-07-28 stateless HTTP adapter using HTTPX, per-request metadata/routing headers, Base64 sentinel encoding for unsafe Mcp-Name values, schema-validated nested `x-mcp-header` extraction and forwarding, JSON or incrementally consumed request-scoped SSE responses (bounded per event), and cursor pagination.
  - Request-scoped progress tokens are sent per call; SSE progress is accepted only when the notification echoes the active token, with malformed numeric progress rejected.
- Exact endpoint host allowlisting; HTTPS for remote hosts; literal loopback-only cleartext HTTP for local fixtures.
- Transport-neutral connection/lifecycle protocols; the FastAPI application composes `MCPServerRegistry` over the same durable `CatalogCache` used by approval fingerprints. Inject `mcp_connection_factory` to enable connections; without it, registration is available but connection attempts fail closed. The embedding operator supplies a policy-enforcing factory.
- Deterministic tool catalog with operator-owned risk labels.
- Central `CatalogCache.validate_arguments(...)` helper for validating untrusted model-supplied JSON against discovered tool schemas; authorization and approval remain separate mandatory checks.
- Durable SQLite approval tickets bound to operator identity, server, tool, canonical arguments and the complete discovered catalog/risk-policy fingerprint; expiry and single-use consumption. Any catalog/schema/description/risk change invalidates previously approved tickets. Tickets created before the operator-binding migration have a NULL operator and cannot be approved or consumed.
- Credential-free local GitHub-shaped MCP fixture.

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

The GitHub-shaped fixture is local-only; it is **not** the official GitHub MCP server and does not configure GitHub access.

## Security boundary

MCP tool annotations and descriptions are untrusted metadata. The host never grants access from those fields. An operator must classify each tool using `CatalogCache.update(..., risk_overrides=...)`; tools default to `write`. Grants are exact to operator, server ID, tool name and risk; a grant for one tool cannot authorize another tool on the same server. Write calls create an approval ticket bound to the initiating operator, server, tool and canonical arguments. The approval operation must receive that same operator identity, and invocation consumes the ticket atomically before the external call. A ticket cannot be transferred or replayed. The caller must authenticate the operator before calling `approve(ticket, operator_id)`; this module does not itself provide an authenticated approval UI.

The HTTP adapter requires an explicit exact-host grant. It rejects URL user-info, query strings and fragments; credentials must be resolved from secret references into headers by the application. It requires HTTPS for remote endpoints and allows HTTP only for literal loopback IP addresses. Headers are excluded from config repr, but secret resolution and log redaction remain mandatory. Keep the MCP SDK at the pinned v1 release: same-origin redirect handling is a security dependency. Do not downgrade it without a redirect credential-leak regression test.

```python
catalog.update(
    "my-server",
    discovered_tools,
    risk_overrides={"list_records": "read", "update_record": "write"},
)
```

Do not mark a tool read-only unless its behavior has been independently reviewed. An MCP server can lie about annotations, return malicious content, or change behavior after discovery.

## Known limitations

- No web UI, task engine, model gateway, Docker deployment, VS Code extension or native execution sandbox yet.
- The registry invokes `negotiate_protocol()` on stateless connections before discovery; legacy SDK connections retain their SDK handshake. The application owns registry shutdown through FastAPI lifespan. A safe connection factory remains application-supplied; the default deliberately fails closed.
- The separate `stateless_http.py` adapter remains an experimental partial implementation of MCP `2026-07-28`; it is reachable through the shared invocation gate's optional `call_tool_with_schema` hook, which supplies the exact schema from the active catalog after authorization and approval checks. It now supports explicit fail-closed protocol selection within the stateless adapter (currently only 2026-07-28). The registry now accepts `StatelessHTTPConfig` and passes it through the application-owned connection factory; an application factory that constructs the stateless lifecycle manager is still required, and no default production factory is shipped; MRTR, subscriptions, resources/prompts, OAuth and registry lifecycle integration also remain outstanding. HTTP stream cancellation is propagated by closing the request-scoped response stream. See [transport notes](docs/MCP_STATELESS_HTTP.md) and the [official specification](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/streamable-http.mdx).
- OAuth authorization lifecycle, resource/prompt APIs and progress subscriptions are not implemented. The registry exposes bounded explicit reconnect; automatic background supervision is not implemented.
- No secure OS keychain integration or authenticated approval operator UI.
- Direct dependency versions (including HTTPX for the stateless adapter) are pinned, but a generated transitive lockfile has not yet been produced.
- Tests for the HTTP adapter, custom-header extraction, timeout, cancellation and incremental SSE parsing are authored but not executed; no live local HTTP MCP server smoke test has run.
- The connector environment can write and read GitHub files but cannot run this repository's Python test suite. Run the commands above in a local checkout before relying on the package.

No hosted CI configuration is added.

## Stateless MCP result-envelope guard (2026-12-22)

The experimental 2026-07-28 HTTP adapter validates the required `resultType`
on every successful JSON-RPC response. Ordinary results must be
`resultType: "complete"`; interim `input_required` results fail explicitly
because MRTR is not implemented; missing or unknown values fail closed. This
prevents an interim request from being mistaken for tool output. Focused
contract tests are in `tests/test_stateless_result_envelopes.py`.

## MCP registry lifecycle invariant

Repeated enable/disable settings updates are idempotent. Reapplying `enabled=true` to an already-enabled, connected server preserves its live transport and `CONNECTED` state; it must not silently orphan a session or trigger a second connection. A regression test covers the repeated-enable path. Run `pytest -q tests/test_mcp_registry.py` from this folder to verify locally.

## MCP shutdown behavior

Registry shutdown attempts to close every registered transport even if an individual
server's cleanup raises an exception. After all servers have been attempted, failures
are reported together as an `ExceptionGroup` (Python 3.11+). This prevents one
misbehaving server from preventing unrelated local or remote MCP transports from
receiving cleanup. Cancellation of the shutdown coroutine is not converted into a
successful shutdown; callers should treat cancellation as an incomplete shutdown.

## Shared MCP invocation boundary

```python
gate = MCPInvocationGate(
    catalog=catalog,
    approvals=approval_store,
    connection_for=connected_server,
    grant_check=operator_grants.allows,
)
```

Call `prepare(operator, server, tool, arguments)` to validate the discovered
schema and create an argument-bound approval ticket for write/consequential
tools. A reviewed operator approval must be recorded in the approval store.
Then call `invoke(..., approval_ticket=ticket)`. Read tools still require an
exact operator grant but do not require a ticket. The gate validates again at
invocation time, checks grants outside the model, consumes write tickets
atomically before transport invocation, and resolves a connection only after
authorization. Never expose approval ticket IDs to the model.

The gate is a reusable primitive, not yet a browser/API endpoint. The product
still needs authenticated operator identity, CSRF protection, durable grant
management and an approval inbox before exposing consequential calls to a UI.


## Model/provider diagnostic traces (new)

A typed metadata-only trace contract is available in `agent_platform.diagnostics`. It records provider/model aliases, API protocol, stage/outcome, failure category, latency, token counts, cache hits, tool-call count, human interventions, and prompt/config versions. Error summaries are bounded and common bearer/API-token patterns plus URL user-info are redacted. See `docs/DIAGNOSTIC_TRACES.md`.

Tests added: `tests/test_diagnostic_traces.py` covers failure-category serialization, credential redaction, bounded summaries, URL user-info redaction, negative/boolean metric rejection, and invalid sanitizer limits. These tests have been committed but have **not** been executed in this environment. The sanitizer is defense-in-depth; callers must never pass prompts, file contents, tool arguments/results, or raw provider payloads into trace fields.


## Consequential MCP write audit invariant (new)

A write or consequential MCP invocation requires a configured audit sink.
The host first persists a `write_intent` event before checking/consuming the
single-use approval ticket. Only after the exact operator-bound, argument-bound
ticket is successfully consumed does it persist `write_authorized`; dispatch
does not occur unless both required audit writes succeed. The catalog fingerprint,
risk classification and validated arguments are rechecked across each awaited
audit boundary to prevent a concurrent catalog refresh from authorizing stale
behavior. If an audit write fails, the invocation fails closed; a ticket already
consumed is deliberately not replayable. Events contain only outcome, server ID,
tool name and operator-owned risk classification; they never contain tool
arguments or credentials. Post-call outcome events remain best-effort, while
pre-dispatch intent and authorization records are mandatory. Read-only calls
retain their existing behavior.

Regression tests cover absent and failing audit sinks and assert that the external
connection receives no call. These tests are committed but require local execution
with `pytest -q tests/test_mcp_invocation.py`.


## Deterministic provider tool-loop harness

`agent_platform.mock_provider.MockChatCompletionProvider` replays scripted
Chat Completions payloads without network access. It exercises normalization,
multi-tool dispatch, exact tool-call ID association, continuation after tool
results, and bounded round/tool-call limits. It is a contract-test adapter,
not a production model provider.

The executor callback is deliberately the security seam: pass the same
operator-grant, schema-validation, approval and audit-gated dispatcher used by
real providers. The mock adapter itself does not authorize tools or make
external calls. Tool results are untrusted data and must not be promoted to
instructions by an agent prompt.

Run its focused tests with:

```bash
pytest -q tests/test_mock_provider.py tests/test_provider_contracts.py
```


## Strict provider capability evidence validation (2026-12-27)

The provider-neutral capability normalizer now rejects non-mapping evidence and
unknown/misspelled feature keys rather than silently dropping them. This prevents
adapter typos from producing a plausible profile with an unnoticed UNKNOWN
feature. Missing known features still remain UNKNOWN, and ambiguous values are
not coerced. Regression coverage is in
`tests/test_provider_capabilities.py`.

Run:

```bash
pytest -q tests/test_provider_capabilities.py
```

This is a contract-validation improvement only; it does not represent a live
provider probe or establish support for any model feature.

## MCP SDK v2 ecosystem compatibility note (2026-12-27)

The current OpenAI Agents SDK documentation declares compatibility with
`mcp>=1.19.0,<3` and describes v2 auto-negotiation with fallback to legacy
`initialize` for older servers. That is evidence about that SDK's adapter,
not proof that this product's direct MCP client and security-sensitive transport
wrappers are v2-compatible. Keep the direct dependency pin unchanged until
transport, redirect, auth, schema, approval, cancellation and failure-path tests
run against v2. The official Python SDK documents stdio, Streamable HTTP, SSE,
OAuth and in-memory testing; the next spike should use those capabilities while
preserving this product's host-side authorization boundary.

References:
- https://openai.github.io/openai-agents-python/mcp/
- https://github.com/modelcontextprotocol/python-sdk
- https://py.sdk.modelcontextprotocol.io/v2/

## Capability probe orchestration

`agent_platform.capability_probe.CapabilityProbeRunner` runs independent adapter-supplied feature probes with bounded concurrency and per-probe timeouts. Explicit Boolean evidence is recorded as supported or unsupported; timeouts, exceptions and ambiguous results remain unknown. Exception messages are discarded, and caller cancellation propagates. This is an orchestration contract, not a claim that a specific model/provider has been probed. See [capability probe notes](docs/CAPABILITY_PROBES.md).


## Local Ollama provider (new)

`agent_platform.ollama_provider.OllamaChatProvider` calls Ollama's native `/api/chat` endpoint with exact model IDs and normalizes native object-valued tool arguments into the provider-neutral contract. The endpoint policy is deliberately loopback-only and rejects hostnames, remote addresses, URL credentials and query/fragment components. The adapter never executes tools: normalized calls must pass through the shared grant/schema/approval/audit gate. Incremental UI delivery, live capability probes and a real Ollama smoke test remain outstanding. See [Ollama provider notes](docs/OLLAMA_PROVIDER.md).


## Ollama NDJSON streaming (2026-12-20)

`agent_platform.ollama_streaming.stream_chat` consumes Ollama's native NDJSON response, enforces chunk/per-line/total-byte budgets, validates the final `done` marker, and normalizes assistant content and tool calls. It buffers the bounded complete turn; incremental UI delivery and tool-result continuation are not yet wired. Tool calls remain untrusted proposals and must pass through the shared grant/schema/approval/audit gate.

Focused tests: `pytest -q tests/test_ollama_provider.py tests/test_ollama_streaming.py`. These MockTransport tests have been authored but not run in the GitHub connector environment.


## Consequential MCP action classification

The MCP catalog applies a conservative risk floor to common high-impact tool names: pull-request creation, merge, publish/release, deploy, delete/destroy, send, permission/grant/revoke, purchase, transfer and push operations are classified as consequential even if a tool server or a lower-risk override labels them otherwise. Consequential calls require a consequential grant and a fresh, exact-argument approval through the host. This is a defense-in-depth heuristic, not semantic understanding: custom tool names still require operator review and explicit risk classification. Unknown tools default to write, never read. See tests/test_mcp_consequential_risk_floor.py.


## Authenticated approval API (new)

A FastAPI router is available at `agent_platform.web.approvals.create_approval_router`.
It exposes the operator-scoped pending inbox, decision history, session-bound CSRF
token retrieval, and explicit approve/reject actions. The embedding application
must inject a verified session dependency; this package does not pretend to
authenticate users or provide a login system. CSRF decisions require
`X-CSRF-Token`; identity is never accepted from request bodies. Arguments and
argument hashes are not exposed by inbox responses.

Install the new pinned dependency with `python -m pip install -e '.[dev]'`.
See [approval API integration and security contract](docs/APPROVAL_WEB_API.md).

Focused tests: `pytest -q tests/test_approval_web_api.py`. They are authored
but have not been run in this GitHub-only environment. The router is an API
slice, not a complete web UI or production deployment.


## Revocable browser sessions

`agent_platform.web.sessions.SQLiteSessionStore` issues opaque session tokens after an upstream login has authenticated an operator, persists only SHA-256 token digests, enforces expiry, and supports explicit revocation. `approval_session_dependency()` validates the HttpOnly browser cookie and projects trusted identity into the approval API. `set_session_cookie()` defaults to Secure, HttpOnly, SameSite=Strict. No login/SSO/MFA endpoint is included; never expose session creation to unauthenticated callers. See [session integration guide](docs/WEB_SESSIONS.md). Tests are authored but runtime verification is pending.


## Minimal browser approval inbox (new)

A small dependency-free approval page is available at `/approvals` through
`agent_platform.web.create_approval_inbox_router`. It requires the same trusted
session dependency as the approval API and never creates sessions or authenticates
users itself. Approve/reject requests use the API's session-bound CSRF token;
dynamic UI values are rendered with `textContent`. See
[approval inbox integration](docs/APPROVAL_INBOX.md).

Focused tests: `pytest -q tests/test_approval_inbox.py tests/test_approval_web_api.py tests/test_web_sessions.py`.
Tests are authored but not executed in the GitHub connector environment.

## Approval inbox pagination concurrency guard

The browser inbox serializes list requests. While a request is in flight, another refresh/load-more request is ignored and the active Load more control is disabled. If a later-page request fails, existing cards and the cursor remain available for retry; the control is re-enabled in the failure path. This prevents duplicate requests from racing against the same keyset cursor. The regression assertion is in `tests/test_approval_inbox.py`. Runtime pytest and real-browser verification are still required.
\n\n## Mutation-risk inference\n\nThe catalog applies a conservative minimum risk floor to common external mutation verbs (including add, assign, request, resolve, unlock, reopen, watch and star). Review, archive, merge, delete, approve, deploy, publish and similar actions are classified as consequential. Operator risk overrides cannot downgrade these inferred actions to read. MCP annotations are untrusted hints: `readOnlyHint` never lowers risk and `destructiveHint` can raise it.\n\nThis is only a defense-in-depth heuristic. Tool names do not prove behavior; unknown tools default to write, and operators must independently inspect each discovered tool before granting access. The regression cases are in `tests/test_mcp_mutation_risk_floor.py`; they have not yet been executed in this connector-only run.\n

## Cross-connection approval race regression

`tests/test_authenticated_approval.py::test_many_independent_store_instances_race_for_one_ticket` starts sixteen independent SQLite store instances simultaneously and asserts exactly one successful ticket consumption. Run it with `pytest -q tests/test_authenticated_approval.py -k many_independent_store_instances`. The test is committed; runtime execution remains pending in environments without a local Python checkout.


## MCP catalog-refresh race regression

`tests/test_mcp_invocation.py::test_catalog_refresh_during_write_intent_audit_blocks_dispatch` simulates a capability/schema refresh while the mandatory pre-dispatch audit sink is awaited. The invocation must fail closed, record `approval_denied`, and make zero transport calls. The ticket is not accepted against the refreshed policy; a fresh prepare/approve cycle is required.

Run locally:

```bash
pytest -q tests/test_mcp_invocation.py -k catalog_refresh_during_write_intent_audit
```

The test is committed and read-back verified; execution is pending because the GitHub connector does not provide a Python runtime.


## Approval web application factory

A composable FastAPI application now mounts the operator approval inbox and session/CSRF-protected approval API. See [the application factory guide](docs/APP_FACTORY.md). The host application remains responsible for authenticating operators before calling `issue_operator_session`; no unauthenticated login or session-issuance route is provided. Runtime tests have been authored but are not yet verified in a local checkout.

## Completion-audit cancellation invariant (2026-12-26)

After an MCP transport call returns successfully, the host starts the succeeded audit event in a shielded task. If the invoking coroutine is cancelled while that audit write is in progress, the host waits for the audit write to finish before propagating cancellation. This avoids returning cancellation while silently dropping the only durable record that the external action completed.

The behavior is covered by tests/test_mcp_invocation_cancelled_audit.py::test_cancellation_during_completion_audit_finishes_audit_before_propagating. Run:

    pytest -q tests/test_mcp_invocation_cancelled_audit.py

This does not make remote writes transactional. A timeout or connection loss during the remote call can still leave the side-effect outcome unknown; consumed approval tickets must not be replayed automatically.

## MCP SDK compatibility watch (2026-12-26)

The official Python MCP SDK v2 is now the stable release line. The upstream release page lists v2.4.1 (2026-12-21); v2 implements protocol revision 2026-07-28 and also serves earlier protocol clients. SDK v1 is in maintenance mode. The current package pin mcp==1.30.1 is intentionally unchanged in this commit: migrating imports/transports without running the full legacy and stateless transport/security suite would be unsafe. The next migration spike must compare (a) retaining v1 plus the experimental stateless adapter, (b) moving the SDK client to v2 with explicit compatibility tests, and (c) isolating v1/v2 behind separate transport adapters. No SDK migration or compatibility claim is implied here.

References:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/
- https://modelcontextprotocol.io/specification/2026-07-28


## Capability probe concurrency regression (2026-12-27)

The provider capability probe runner now has focused regression coverage for two operational invariants: the configured concurrency ceiling is never exceeded, and cancellation of the parent probe run cleans up its in-flight child probe. The observations are also asserted to remain in deterministic feature-name order regardless of completion scheduling.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_capability_probe.py tests/test_capability_probe_concurrency.py
```

The new test file is committed, but the GitHub connector cannot execute Python; runtime verification is pending. This test does not claim any real model/provider capability. It validates only the probe orchestration contract.

### MCP SDK compatibility decision (reviewed 2026-12-27)

The official Python SDK release page currently lists v2.4.1 (2026-12-21) as the newest v2 release. SDK v2 is the stable line and supports the 2026-07-28 protocol revision while retaining compatibility with earlier protocol clients; v1 is maintenance-only. The product remains pinned to mcp==1.30.1 for now. The existing host and transport suite includes security-sensitive redirect, approval, cancellation, and legacy connection behavior; upgrading the dependency without executing those tests would be an unverified breaking change. The next migration step is a dedicated v2 adapter/compatibility spike with the complete local test suite, not an in-place pin bump.

References:
- https://github.com/modelcontextprotocol/python-sdk/releases
- https://py.sdk.modelcontextprotocol.io/v2/


## Application-owned MCP registry lifecycle

The FastAPI factory exposes the registry as `app.state.mcp_registry` and shares its catalog with `app.state.mcp_catalog`. Supply `mcp_connection_factory` only after configuring executable allowlists, workspace scope, HTTP endpoint grants and secret resolution. Omitting the factory does not disable registry configuration, but every connection attempt fails closed. FastAPI lifespan closes registered transports on shutdown.


## Host-scoped stdio MCP connections

The FastAPI factory can construct a restricted local stdio factory by supplying both `mcp_allowed_commands` and `mcp_workspace_root`. The allowlist must contain absolute, existing executable paths. The host fixes the workspace root; server configuration cannot widen it, and working directories outside it are rejected. Stdio child processes receive an empty environment (`env={}`) so they do not inherit host model/API credentials. Per-server environment variables and secret references are not enabled yet. Remote HTTP transports still require a separately injected endpoint- and egress-enforcing factory. This is a restricted local stdio slice, not the guided server settings UI or a complete MCP manager.


## GitHub MCP integration reference

A credential-safe manual setup reference for the official GitHub MCP Server is available in [docs/GITHUB_MCP_INTEGRATION.md](docs/GITHUB_MCP_INTEGRATION.md). It documents remote OAuth-host setup and a local read-only Docker example. This is an operator reference only: no GitHub credentials are configured and the platform's OAuth lifecycle and in-product connection wizard remain unimplemented.


## MCP SDK v2 invocation guard regressions (2026-12-30)

The isolated v2 adapter contract suite now also verifies that blank tool names
and non-object arguments are rejected before transport dispatch, that validated
arguments and the configured timeout are forwarded unchanged, and that calls
fail closed when the connection is not open.

Run locally:

```bash
cd agent-platform
pytest -q tests/test_mcp_sdk_v2_contract_guards.py
```

These are authored regression tests, not executed test results. The GitHub
connector can inspect and commit source but does not provide a Python runtime.
The production dependency remains pinned to SDK v1.30.1; this adapter remains
opt-in and import-lazy until the v2 transport/auth/lifecycle matrix is run.


## Linux benchmark manifest validator (2026-12-30)

A dependency-free validator now checks the versioned Linux kernel benchmark
manifest before an evaluation runner consumes it. It verifies required task
fields, unique task IDs, non-empty evidence/pass criteria, scoring weights
(total 100), threshold bounds, required run-evidence fields, and the pinned
40-character Git revision.

Run from this folder:

```bash
python evals/validate_manifest.py evals/linux_kernel_driver_v1.json
pytest -q tests/test_eval_manifest_validator.py
```

The validator is a manifest-integrity gate, not a benchmark runner. The
benchmark remains specification-only until synthetic fixtures, isolated
worktree execution, and scoring evidence are implemented and run. These tests
are committed but have not been executed in the GitHub connector environment.


## Strict benchmark manifest schema validation (2026-12-31)

The dependency-free validator now enforces the complete required top-level structure,
the exact five scoring dimensions (unknown scoring keys are rejected), non-empty
task category/objective text, unique run-evidence fields, a required pinned revision,
and positive execution timeout/repeat counts. Boolean values are explicitly rejected
as numeric scoring weights. This prevents an accidental or misspelled metric from
being silently included in the scoring total.

Run the focused gate:

```bash
python evals/validate_manifest.py evals/linux_kernel_driver_v1.json
pytest -q tests/test_eval_manifest_validator.py
```

The additional negative cases are committed but have not been executed in the
GitHub connector environment. This is manifest input hardening only; it does not
execute benchmark tasks or establish model performance.


## MCP catalog identity validation (2026-12-31)

The experimental stateless HTTP transport now rejects tool catalogs containing
blank/non-string names, non-object input schemas, or duplicate tool names across
any page. Duplicate names are ambiguous because downstream catalogs and approval
fingerprints identify tools by server plus tool name; silently accepting a
collision could bind a model proposal to the wrong schema. Invalid
`x-mcp-header` annotations continue to invalidate only their individual tool
definition, as required by the transport's current handling.

Regression coverage is in
`tests/test_stateless_catalog_integrity.py` (same-page duplicates,
cross-page duplicates, and malformed names). Runtime execution remains pending
because the connected GitHub environment does not provide the repository's
Python test runtime.


## Bounded MCP reconnect behavior

`MCPServerRegistry.reconnect(server_id, max_attempts=3, base_delay=0.25, max_delay=2.0)`
performs a fresh transport connection and capability discovery using bounded
exponential backoff. It retries only connection/discovery; it never replays a
tool invocation. Cancellation propagates immediately. Invalid retry policies
are rejected before disconnecting the current transport. A transport cleanup
failure aborts reconnect because the old process/session lifecycle is uncertain.

The registry does not run a background reconnect loop. The application or
operator decides when to call `reconnect`, which avoids surprise network
activity and makes reconnects auditable. A registry that has begun shutdown rejects both new registrations and
new connection attempts, including reconnects of previously registered servers. Reconnection refreshes the catalog via
the normal `connect` path, so capability fingerprints and outstanding approval
tickets are recalculated/invalidated by the existing catalog and approval
mechanisms.

Regression coverage is in `tests/test_mcp_registry.py`:
- transient discovery failure followed by successful fresh connection;
- bounded attempts on persistent failure;
- invalid policy rejection;
- cancellation during backoff.

Run `pytest -q tests/test_mcp_registry.py` locally. Execution remains pending
in the GitHub-only environment.


## MCP reconnect retry policy (2027-01-01)

The registry's explicit `reconnect()` retries only transient transport failures by default: `ConnectionError`, `TimeoutError`, and `OSError`. Invalid tool schemas, protocol negotiation failures, disabled-server errors, and policy/configuration errors fail immediately rather than reopening the same server repeatedly. SDK-specific transport exceptions may be added explicitly with the `retryable_errors` argument. Retry attempts are bounded, backoff is exponential, cancellation propagates, and tool invocations are never replayed. Capability discovery runs again on every successful connection, so the catalog fingerprint changes when tool schemas, descriptions, annotations, or operator risk labels change.

Run `pytest -q tests/test_mcp_registry.py tests/test_mcp_reconnect_policy.py` from `agent-platform/` to verify the reconnect behavior. The GitHub connector used for repository maintenance is separate from the product's MCP integration; no user GitHub MCP credentials are configured by these commits.

## MCP SDK compatibility note (2027-01-01)

The official Python SDK now identifies v2.4.1 (released 2026-12-21) as its latest release. The v2 line implements the 2026-07-28 protocol revision and is a breaking change from v1; v1 is in maintenance mode. This product remains pinned to `mcp==1.30.1` for now because its stdio and Streamable HTTP adapters use v1 APIs and depend on the current redirect behavior. A migration must include protocol negotiation, same-origin redirect/credential-leak regressions, stdio environment isolation, cancellation, timeout, and local/remote transport contract tests before changing the pin. See the [official SDK release notes](https://github.com/modelcontextprotocol/python-sdk/releases) and [v2 migration documentation](https://py.sdk.modelcontextprotocol.io/whats-new/).
