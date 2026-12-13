# Diagnostic trace schema

The version-1 trace is a bounded, privacy-oriented record of task/stage failures.
It carries correlation identifiers, stage/category, provider/model identifiers,
duration, token counts, tool name, stable error code and bounded metadata.
Categories distinguish model reasoning, provider protocol, context truncation,
retrieval, tool schema, orchestration/state, execution safety and validation.

Do not attach prompts, repository contents, raw tool results, authorization
headers or environment values. The serializer redacts secret-like keys and
common bearer/key-value patterns, truncates strings/collections and rejects
negative metrics. Redaction is defense-in-depth, not permission to log arbitrary
untrusted payloads. Adapters should emit explicit safe fields only.

Run:

    pytest tests/test_model_diagnostics.py -v

Persistence, trace correlation across retries, metrics export and UI inspection
are not yet wired into the task runner.
