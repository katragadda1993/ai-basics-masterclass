# Provider protocol contract tests

Provider adapters must normalize wire responses into a strict internal turn before
the orchestrator can dispatch any tool. The initial contract targets the
Chat-Completions response shape and validates exactly one choice, message type,
finish reason, unique call IDs, function names, JSON-object arguments and
tool-result ID association.

Malformed/truncated arguments fail closed. This module does not make a request,
claim provider compatibility, or implement streaming assembly. Each adapter must
add wire-level fixtures for its actual provider and report capability evidence
separately. A successful parser test is not an end-to-end tool-calling probe.

Run:

    pytest tests/test_model_protocol_contract.py -v

Future streaming tests must cover fragmented tool-call IDs/names/argument deltas,
interleaved calls, terminal finish reasons, cancellation and incomplete streams.
Never dispatch a partially assembled call.
