# Product status addendum — 2026-12-14 (diagnostic metric integrity)

This increment continues the provider diagnostics workstream in `agent-platform/`. It does not modify curriculum content or the `workflow-platform/` prototype.

## Shipped

- `src/agent_platform/models/diagnostics.py`: added strict runtime validation for `duration_ms`, `input_tokens` and `output_tokens`. Values must be actual non-negative Python integers or `None`; booleans, floats, strings and negative integers are rejected. This avoids Python's `bool`-is-an-`int` behavior and prevents malformed provider accounting from entering traces.
- `tests/test_model_diagnostics.py`: added parametrized rejection cases for boolean, fractional, string and negative metrics, plus a zero/None acceptance case.
- Existing redaction regex behavior was preserved after source review; secret redaction tests remain in the same test module.

## Commits

- `024c7fd3de2417fc0c6dd8c09b411b3206974576` — strict metric validation
- `32abb9c78e791833fab7c1e369c12f1e0fbf8533` — invalid metric regression cases
- `777d34b97d1ddce3fd00b5144ba6873eec627438` — preserve regex escaping
- `c2bfde8d5ceec0e065308ce90323e6ab9e32afcd` — strictly typed regression test setup

## Verification status

GitHub accepted the source and test commits. The repository connector does not provide a local checkout or Python execution environment in this run. Therefore pytest, Ruff, mypy, security/dependency scans and application smoke checks were **not run**. No test pass or deployment-readiness claim is made. No hosted CI was added.

## Design alternatives and trade-off

1. Coerce values to integers — rejected because strings, fractional values and booleans can silently corrupt accounting.
2. Accept any numeric type — rejected because fractional milliseconds/token counts have no defined meaning in this schema.
3. Require exact non-negative integers, allowing `None` for unavailable measurements — selected because it keeps trace semantics stable across providers and preserves explicit unknown values.

## Adversarial and recovery considerations

Malformed provider responses must fail at trace serialization rather than be normalized into plausible measurements. A failed trace write must not cause a task to be marked successful; callers should preserve the original task outcome and record a bounded validation failure. The new cases exercise type and sign rejection, but they have not been executed in this environment. Further tests should cover very large integers, persistence round trips, concurrent trace writes and malformed provider token usage before claiming the accounting path complete.

## Benchmark impact

This change protects metric integrity but does not improve or measure model task success. It prevents invalid duration/token values from contaminating future latency, token-efficiency and cost comparisons. No benchmark score or model ranking is claimed.

## Next milestone

Execute the full local quality gate from a clean checkout, including the updated diagnostic tests. Continue the approved MCP inbox ADR: keep all approval-decision endpoints absent until authenticated operator identity, CSRF, safe action metadata and durable decision audit are implemented and tested. Then build the deterministic no-model benchmark runner and machine-readable evidence aggregation.
