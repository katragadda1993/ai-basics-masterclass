# Model capability profiles

## Purpose

The model gateway must not infer full protocol compatibility from a provider label or
an OpenAI-compatible URL. Every capability is represented as supported, unsupported,
or unknown, with evidence provenance. Unknown is never treated as supported.

The initial contract in `src/agent_platform/models/capabilities.py` is provider-neutral.
It records API protocol, model ID, context/output limits, Chat Completions, Responses API,
tool calls, parallel calls, structured output, streaming, reasoning controls, cancellation,
and token accounting. Profiles are credential-free and safe to persist in diagnostics.

## Evidence levels

- **observed**: returned by a provider metadata probe; this does not replace an end-to-end
  request/response contract test.
- **declared**: configured by an operator or provider documentation.
- **unknown**: not established; orchestration must use a conservative fallback.
- **unsupported**: the selected adapter does not implement the feature.

The Ollama metadata mapper reads the model's reported `capabilities` and context metadata.
It deliberately does not infer parallel tool calls, structured output, cancellation or
token accounting. Tool support from metadata still requires a runtime contract test before
an agent can rely on it.

## Probe strategy alternatives

1. Static provider-wide assumptions: cheap, but misclassifies gateway/model combinations.
2. Metadata-only probes: safe and inexpensive; selected as the first capability inventory.
3. Active feature probes: stronger evidence but may consume tokens or trigger model behavior.
   Add these as explicit, bounded operator-initiated tests, never silently during startup.

A future active probe must use synthetic prompts, no tools with external side effects, strict
timeouts, bounded output, and a sanitized trace. It must test tool-call IDs, malformed
arguments, multiple calls, streaming assembly, tool-result association and continuation.

## Failure taxonomy

Use stable categories in traces: `model_reasoning`, `provider_protocol`,
`context_truncation`, `retrieval`, `tool_schema`, `orchestration_state`,
`execution_safety`, and `validation`. Never include credentials, authorization headers,
raw secret-bearing environment variables or unredacted tool payloads in a trace.

## Current limitations

This is a typed capability contract and Ollama metadata mapper, not a complete multi-provider
gateway. The existing application still uses its Ollama-specific chat adapter. OpenAI-compatible
gateways, Responses API, dedicated commercial adapters, active probes, streaming assembly,
token accounting and the diagnostic trace pipeline remain planned. No provider compatibility
or model-quality claim is made until contract tests run against the actual configured endpoint.
