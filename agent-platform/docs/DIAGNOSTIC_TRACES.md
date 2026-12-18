Diagnostic trace contract (version 1)

The DiagnosticTrace API is a metadata-only record for comparing model/provider and orchestration runs. It classifies failures as model reasoning, provider protocol, context truncation, retrieval, tool schema, orchestration/state, execution, or validation.

Privacy boundary: never place prompts, repository excerpts, tool arguments/results, authorization headers, API keys, or raw provider payloads in a trace. sanitize_error is defense-in-depth for short error summaries, not a substitute for structured error codes or secret-reference handling. Provider/model IDs should be configured aliases, not credential-bearing endpoint URLs.

Record latency, input/output tokens, cache hit, tool-call count, human interventions, prompt version, and config version when available. Unknown measurements remain null; do not estimate them.

Assign the earliest evidenced failure layer. Keep reasoning failures separate from retrieval and validation failures.
