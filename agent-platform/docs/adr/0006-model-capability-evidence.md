# ADR-0006: Model capability evidence and active-probe boundary

- Status: Accepted
- Date: 2026-12-15
- Scope: model/provider capability discovery in `agent-platform/`

## Context

The local Ollama metadata endpoint returns a provider-neutral capability profile. Its evidence field distinguishes `declared`, `observed`, `unknown` and `unsupported`. Ollama model metadata can report a tool capability, but that is not proof that the configured server/model combination correctly handles tool-call IDs, malformed arguments, multiple calls, continuation, streaming deltas, cancellation or usage accounting.

The platform must support local, organization-hosted and commercial providers without assuming that an OpenAI-compatible URL implements every OpenAI API feature. A capability result also needs to identify the endpoint/model/version and the test harness that produced it; otherwise cached results can be mistaken for current behavior.

## Decision

Keep metadata inspection side-effect-free and label it as declared metadata, never as a conformance test. Add active capability probes only as an explicit operator action, separate from ordinary task execution and model listing.

An active probe must:
1. Use a synthetic prompt and synthetic tool with no user files, repository content, secrets or connected external tools.
2. Show the exact endpoint/provider/model and disclose that a small number of test requests will be sent before the operator starts it.
3. Run only against the selected profile; never perform implicit hybrid escalation.
4. Use a bounded deadline, bounded request/token budget and explicit cancellation.
5. Record sanitized request/response protocol evidence, not raw prompts, credentials, headers or arbitrary model output.
6. Distinguish metadata-declared support from runtime-observed behavior. Unknown remains unknown; a failed probe is not proof of universal unsupported behavior.
7. Store a fingerprint over provider adapter version, endpoint identity (without credentials), exact model ID, server/model version where available, protocol and probe-suite version. Invalidate results when any component changes.
8. Avoid real side effects: synthetic tool calls are intercepted by a local harness and never dispatched to connected MCP/native tools.
9. Test tool-call ID association, multiple tool calls, JSON argument parsing, malformed/truncated arguments, finish reasons, tool-result continuation, streaming assembly, cancellation and token-usage presence independently.
10. Emit the diagnostic failure taxonomy already used by the product: provider protocol, tool schema, orchestration/state, context truncation, execution or validation. Do not collapse all failures into “model unsupported”.

## Alternatives considered

| Approach | Decision |
|---|---|
| Infer all capabilities from provider name or OpenAI compatibility | Rejected: gateways and model implementations differ materially. |
| Trust model-card/Ollama metadata as runtime proof | Rejected: metadata is useful evidence but does not validate the wire contract. |
| Probe automatically on every task | Rejected: wastes tokens, adds latency and may disclose data unexpectedly. |
| Explicit synthetic contract probe with versioned evidence and invalidation | Selected: bounded, repeatable and isolated from real tools and user data. |
| Treat every failed probe as unsupported forever | Rejected: transient endpoint errors and harness incompatibility must remain distinguishable. |

## Failure and adversarial cases

- Endpoint changes after a successful probe: profile fingerprint changes and the old result is stale.
- Gateway accepts chat but ignores tool choice: tool-calling probe fails with protocol evidence; normal text-only operation may remain available.
- Model emits malformed or truncated arguments: classify parser/protocol failure and never dispatch.
- Model fabricates a tool result or reuses a call ID: harness rejects unmatched/duplicate IDs.
- Stream ends before a terminal finish reason: mark incomplete; do not continue from guessed partial state.
- Probe cancellation races with response completion: terminal state is persisted once; no tool is dispatched.
- Provider usage fields are absent: record token counts as unknown, never infer them from character length.
- Hybrid routing is enabled elsewhere: the probe still targets only the selected profile and shows its destination before execution.
- Prompt injection appears in a provider error or model output: treat it as untrusted diagnostic data and escape it in the UI.

## Verification required

- Mocked provider contract tests for all ten behaviors above, including negative/truncated payloads.
- Tests proving probe traffic contains no repository files, user prompts, secrets or connected tool schemas.
- Local-only test proving the configured local-only profile rejects non-loopback endpoints before any request.
- Fingerprint invalidation tests for endpoint, model ID, adapter version and probe-suite version changes.
- Cancellation/deadline tests and concurrent probe idempotency tests.
- UI/API tests proving metadata inspection is not labeled “runtime verified”.
- Optional live smoke tests must be operator-triggered and must not require sharing credentials with the platform maintainers.

## Consequences

- The current Ollama endpoint remains a metadata inspection endpoint, not a runtime conformance claim.
- Runtime capability evidence must be opt-in and synthetic.
- The benchmark harness must consume capability profiles as evidence, but must not treat a profile alone as task-success evidence.
- No new model provider, active probe endpoint or tool dispatch is enabled by this ADR.
