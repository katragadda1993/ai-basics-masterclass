# Diagnostic trace contract

The canonical trace model is `agent_platform.models.traces.DiagnosticTrace`.
Keep provider-specific data out of this type. It records stable identifiers,
stage/status, elapsed time, optional provider/model/protocol labels, token counts,
cache-hit state and a bounded safe error code.

## Failure taxonomy

- `model_reasoning`: the model produced an incorrect or unusable decision.
- `provider_protocol`: request/response framing, tool-call parsing or provider API mismatch.
- `context_truncation`: relevant input was omitted or clipped by a context/output limit.
- `retrieval`: repository or knowledge retrieval returned missing/irrelevant evidence.
- `tool_schema`: tool discovery, schema validation or argument construction failed.
- `orchestration_state`: task/run state transition, checkpoint or tool-result association failed.
- `execution`: command or tool execution failed.
- `execution_safety`: execution was rejected by a sandbox or permission boundary (legacy-compatible subcategory).
- `validation`: tests, static checks or independent review rejected the result.

## Privacy invariant

The dataclass serializes only declared fields. Do not add prompt text, source contents,
HTTP headers, credentials, tool arguments or raw response bodies. Use `safe_code`
for a stable, non-sensitive error identifier rather than an exception message. Provider
and model identifiers are labels, not secrets.

## Verification

```bash
pytest -q tests/test_diagnostic_traces.py tests/test_diagnostic_trace_contract.py
```

This commit completes the shared taxonomy contract and regression cases. It does not
claim every provider or MCP path emits these events yet; instrumentation and task-level
correlation wiring remain separate integration work.
