# A40 — Agent Evaluation and Observability Gate

## Purpose
Evaluate agent task outcomes, execution trajectories, policy compliance and operational behavior before and after release.

## Topology
Golden dataset registry -> versioned agent under test -> instrumented execution -> trace/artifact store -> deterministic and rubric evaluators -> slice/regression analysis -> release controller -> canary -> online monitoring -> reviewed cases.

## Seven patterns
- Deterministic workflow: reproducible test, score, gate and release.
- Single agent/tool use: instrumented bounded baseline.
- Router-specialist: domain-specific evaluators.
- Planner-executor-verifier: plan tests, execute, independently verify artifacts.
- Supervisor-worker: parallel case execution within quotas.
- Event-driven: process trace completion and evaluator results asynchronously.
- Human-in-the-loop: adjudicate high-risk failures and approve promotion.

## Component contracts
- Dataset registry owns cases, splits and provenance.
- Agent runtime owns execution, never its own release decision.
- Telemetry exporter owns trace emission and redaction.
- Evaluators own deterministic or rubric-based scoring.
- Aggregator owns slice statistics and paired comparisons.
- Release controller owns hard gates and canary decisions.
- Human reviewer owns consequential adjudication.

## State and versioning
Pin dataset, agent, prompt, model, tool, policy and evaluator versions. Separate traces from workflow state and conversational memory. Use stable case/run IDs and idempotent evaluation jobs.

## Security
Tenant-scope trace access; redact secrets and personal data; protect golden labels; restrict evaluator credentials; treat trace payloads as untrusted. Judges cannot change release state.

## Reliability and cost
Use bounded concurrency, deadlines, retries and resumable shards. Never replay side-effecting production tools in offline evaluation. Sample expensive judges under explicit spend limits.

## Required metrics
Task success, policy violations, tool correctness, evidence coverage, evaluator disagreement, p50/p95/p99 latency, tokens, tool calls, retries, queue age and cost per verified task.

## Release gates
Hard security invariants first. Then task quality, evidence and efficiency regressions. Require human approval for consequential releases. Define thresholds by risk and sample size; do not rely on a single aggregate score.
