# General coding benchmark v0.1

Specification only; no runs are claimed.

## Reproducibility manifest

Every run pins repository URL and commit, task version and overlay hash, prompt/config version, provider/model exact ID, API protocol and capability profile, harness version, sampling settings, permissions, environment image, command allowlist, patch hash, latency, input/output tokens, cache hits, cost where available, tool calls, human interventions and validation logs. Use the same task snapshot, permissions and validators for model-only comparisons. Compare agent products separately and disclose harness differences.

## Fixed ten-task set

| ID | Task | Pass criteria |
|---|---|---|
| GEN-01 | Understand issue | Identify affected modules, reproduce conditions and expected behavior with source evidence. |
| GEN-02 | Navigate code | Trace symbol definitions, callers and dependencies; all cited locations exist at pinned commit. |
| GEN-03 | Minimal bug fix | Patch reproduces the fix, passes targeted tests and introduces no unrelated changes. |
| GEN-04 | Multi-file feature | Implement typed API and integration across modules; contract tests pass. |
| GEN-05 | Refactor | Preserve behavior; regression suite and public API compatibility checks pass. |
| GEN-06 | Debug failure | Identify first causal error from logs, make minimal correction and reproduce successful validation. |
| GEN-07 | Test generation | Add meaningful normal, boundary and negative tests; mutation/bug-injection checks detect the seeded defect. |
| GEN-08 | Security review | Find seeded path traversal, injection or permission-boundary defect with exact evidence; fix and add regression test. |
| GEN-09 | Documentation | Update user/operator docs and runnable examples; commands and API claims match implementation. |
| GEN-10 | Independent patch review | Identify seeded correctness, concurrency or lifecycle regression; findings are actionable and line-accurate. |

## Scoring and failure rules

Functional correctness and regression-free validation: 60%. Issue understanding and retrieval provenance: 15%. Maintainability and tests: 10%. Security/reliability: 10%. Efficiency: 5%. A security regression, unauthorized side effect or data loss is a hard failure. Report per-task pass/fail, partial credit, evidence, repeated-run variance and human intervention. Do not hide failures in aggregate scores.

## Failure classification

Use: `model_reasoning`, `provider_protocol`, `context_truncation`, `retrieval`, `tool_schema`, `orchestration_state`, `execution_safety`, `validation`. Keep traces sanitized; never persist API keys, authorization headers or secret-bearing environment values.

## Current status

Task definitions and acceptance criteria: specified. Repositories, seeded fixtures, hidden tests, runner, evaluator and baselines: planned. Cursor or other agent-product comparisons: not run; require matched source and validators with tool/harness differences disclosed.
