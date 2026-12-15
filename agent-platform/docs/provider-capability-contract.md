# Provider capability and diagnostic contract

**Status:** schema contract added; runtime integration and tests are pending. This document intentionally does not imply that metadata inspection proves runtime compatibility.

## Deterministic profile identity

Each typed capability record exposes a SHA-256 `profile_hash` over canonical, sorted JSON of the credential-free profile. The fingerprint is stable across mapping-key order and changes when any capability evidence or limit changes. Use it as one input to provider-profile cache invalidation; it is not an endpoint identity, a proof of runtime support, or a substitute for recording adapter/model versions. Timestamps and credentials are deliberately excluded.

## Capability evidence levels

A provider profile must distinguish three evidence levels:

1. **Declared** — documented by the provider or adapter; record the source/version.
2. **Observed** — verified by a bounded, user-triggered probe against the exact configured model and endpoint.
3. **Unknown/unsupported** — never promote an unknown feature to supported based on an OpenAI-compatible URL or model family.

Track Chat Completions, Responses API, tool calls, parallel tool calls, structured output, streaming, cancellation, reasoning controls, context/output limits, usage accounting and error mapping independently. Probe results must include model ID, provider/adapter version, timestamp, endpoint identity without credentials, and a deterministic profile hash. Never include API keys, authorization headers, prompt bodies, source files or raw provider error bodies in diagnostic traces.

Ollama `/api/show` metadata is a local metadata probe only. It does not test tool-call IDs, malformed arguments, streaming assembly, cancellation or continuation after tool results. The current API endpoint must be described as metadata inspection, not a complete capability certification.

## Contract-test matrix

The provider adapter contract suite should use deterministic mocked HTTP responses and assert:

| Case | Required invariant |
|---|---|
| Single tool call | Stable call ID and exact tool name preserved |
| Multiple tool calls | All calls retained in provider order; no silent truncation |
| Malformed/truncated arguments | Structured protocol failure; never execute partial JSON |
| Tool result association | Result is attached to the originating call ID |
| Finish reasons | Stop/tool-call/length/error are not conflated |
| Streaming | Deltas assemble to the same canonical message as non-streaming |
| Cancellation | Request aborts and task reaches a terminal cancelled state |
| Unsupported feature | Explicit fallback or actionable unsupported result |
| Usage accounting | Missing usage remains null/unknown, never guessed |
| Error mapping | Sanitized category and status; no secret-bearing raw body |

Add real local-server smoke tests as opt-in checks. They must not ask the user to paste credentials into logs or diagnostics. Cloud tests require explicit opt-in and an outbound-data disclosure.

## Diagnostic trace contract

`schemas/diagnostic-trace-v1.schema.json` is the versioned, allowlisted trace shape. It intentionally has no arbitrary prompt, completion, header, environment, filesystem-content or raw-error fields. The producer must set `redaction_applied: true` only after a redaction pass; the schema flag is not itself proof of redaction.

Failure categories separate reasoning, provider protocol, context truncation, retrieval, tool schema, orchestration/state, unsafe execution, execution, validation, timeout and cancellation. Evidence summaries must be short, sanitized and useful for reproduction. Correlation IDs are opaque. Never put MCP tool output or repository content into a trace summary without sanitization.

## Design alternatives reviewed

- **Probe every feature by sending synthetic prompts automatically:** broad coverage, but risks unexpected cost and outbound data. Not the default.
- **Trust provider/model metadata:** cheap and private, but often overstates actual runtime behavior. Retained only as declared evidence.
- **Metadata-first plus explicit bounded contract probes:** chosen. It keeps setup private and cheap while allowing users to validate exact protocol behaviors on demand.

Failure/recovery cases to preserve in tests: endpoint disconnect mid-stream, duplicate tool-call IDs, timeout after a partial delta, malformed continuation, provider returning usage only at stream end, and a retry that would duplicate an already-dispatched side effect. Provider retries must never replay a tool action; tool idempotency and approval belong to the orchestration layer.

## Next implementation step

Wire the trace model into provider and task execution boundaries, then add mocked adapter contract tests. Keep this schema additive and versioned; do not change the task API merely to emit diagnostics. Add a local-only egress test before claiming the privacy guarantee is verified.
