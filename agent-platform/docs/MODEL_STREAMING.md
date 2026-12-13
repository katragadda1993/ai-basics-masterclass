# Provider streaming contract

The ChatCompletionStreamAssembler implements a bounded, protocol-only assembler for
OpenAI-shaped streaming chunks. It supports fragmented content and tool-call IDs,
names and JSON argument strings, and deterministic ordering by tool-call index.

It does not dispatch tools. Callers must pass the completed AssembledToolCall
through the same schema, grant and approval checks used by non-streaming responses.
A stream ending without a finish reason, with truncated JSON, duplicate IDs,
non-object arguments, conflicting finish reasons or an exceeded byte budget fails
closed. A provider that emits more than one choice per chunk must be adapted before
this boundary.

Run the focused contract tests:

    pytest tests/test_model_streaming.py -q

This is an adapter primitive, not evidence that any configured provider actually
supports streaming. Provider capability remains unknown until an explicit contract
probe succeeds.
