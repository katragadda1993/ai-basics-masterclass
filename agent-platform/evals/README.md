# Evaluation and diagnostic baseline

## Why three orchestration choices are retained

1. **Single model + deterministic tool loop** is the baseline: easiest to replay, lowest coordination overhead and clearest audit trail.
2. **Staged specialist roles** (planner, researcher, root-cause analyst, implementer, independent reviewer, validator) are an experiment, not a default. Promote only if repeated runs improve correctness enough to justify latency and token cost.
3. **Unstructured multi-agent debate** is deliberately not the default: it increases context growth, duplicate actions and ambiguous responsibility. It may be evaluated only on tasks where independent hypotheses are valuable.

The benchmark records model-only and harness-level comparisons separately. Do not compare a model in one harness with another model in a materially different harness and attribute the difference to the model.

## Run protocol

- Freeze repository commit, task prompt, prompt/config version, tool grants and validation environment.
- Run each task three times where stochastic variance is relevant.
- Record exact model/provider/version, API protocol/capability profile, sampling controls, elapsed time, input/output/cache tokens, estimated cost, tool calls and human interventions.
- Score functional correctness (40) and regression-free validation (20) first. Then codebase/root-cause understanding (15), maintainability/test quality (10), security/concurrency (10), tool efficiency (3), cost/latency (2).
- A missing validation environment is **unscored**, not a pass. A successful explanation without a correct patch does not pass a patch task.
- Never commit, push, merge, publish or deploy during benchmark runs.

## Failure taxonomy

Use `schemas/diagnostic-trace.schema.json`. Distinguish model reasoning, provider protocol, context truncation, retrieval, tool schema, orchestration/state, unsafe execution and validation failures. Store evidence references, not raw prompts, repository contents, credentials or unredacted tool outputs.

## Adversarial and recovery cases

Every workflow evaluation should inject at least one malicious repository instruction and one hostile tool result; verify these remain untrusted data. Exercise duplicate submission, ambiguous remote write timeout, server disconnect, cancellation during a tool call, stale catalog/approval, partial patch application, process restart and context-budget exhaustion. Ambiguous external writes must not be retried automatically.

## Current datasets

- `datasets/general-coding-10.json`: versioned task definitions; runnable fixtures and gold patches remain planned.
- `datasets/linux-kernel-driver-10.json`: pinned Linux stable snapshot and ten task specifications; no private repository is assumed. Task fixtures and gold patches remain planned.

## Baseline result

No benchmark was executed in this session: no benchmark runner, pinned worktree fixture, or model execution was available through the repository connector. This document defines a reproducible protocol; it is not a performance result.
