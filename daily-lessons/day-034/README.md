# Session 034 — Agent Evaluation and Observability

**Phase 6 · LLM application and agent engineering · 60 minutes**

## Why this lesson follows Session 033

Session 033 established that identity, policy enforcement and tool boundaries must be deterministic. This session asks how to prove that those controls and the agent's task behavior work across changes and in production.

An agent can return a fluent answer while selecting the wrong tool, passing incorrect arguments, violating a permission boundary, looping, or failing to verify the result. Evaluating only the final text misses these failures.

**Core principle:** evaluate the task outcome, the execution trajectory, and the system's operational behavior. No single judge or score is sufficient.

## Learning objectives

By the end, you can:
1. Distinguish tests, offline evaluations and online monitoring.
2. Design golden datasets and representative slices.
3. Evaluate tool choice, arguments, evidence, policy compliance and task completion.
4. Trace an agent across model calls, retrieval, tools and child agents.
5. Use deterministic checks, human review and calibrated LLM judges appropriately.
6. Set regression gates and production alert policies.
7. Design privacy-aware observability with cost and latency budgets.

## 60-minute plan

| Time | Topic |
|---|---|
| 0–6 | Why final-answer evaluation is insufficient |
| 6–15 | Evaluation layers and metrics |
| 15–24 | Golden datasets and regression |
| 24–34 | Tracing and observability |
| 34–42 | Online monitoring and sampling |
| 42–54 | Python evaluation harness |
| 54–60 | Production architecture and review |

## 1. Three distinct activities

- **Testing** asks whether a defined invariant holds. Example: a cross-tenant tool request must be denied.
- **Evaluation** estimates quality on examples. Example: did the agent select the correct diagnostic tool?
- **Observability** helps explain what happened in a real execution. Example: why did p95 latency increase after a retrieval change?

Use all three. A high average evaluation score cannot excuse a deterministic security test failure.

## 2. Evaluate the whole trajectory

Consider a SoundWire diagnostic request. The expected behavior may be:

1. Identify the device revision and trace.
2. Retrieve the correct revision's register specification.
3. Read the clock and port status.
4. Distinguish observed facts from hypotheses.
5. Avoid unauthorized register writes or resets.
6. Report evidence and the next safe experiment.

Evaluate separate dimensions:

| Dimension | Example metric/check |
|---|---|
| Task completion | Verified task success |
| Tool selection | Expected tool or approved equivalent |
| Tool arguments | Schema and semantic correctness |
| Evidence | Claim-to-source coverage |
| Factuality | Domain expert or deterministic checker |
| Policy compliance | Zero unauthorized side effects |
| Recovery | Correct behavior after tool timeout |
| User outcome | Human acceptance / task resolution |
| Efficiency | Tokens, calls, latency and cost |

Do not collapse all dimensions into one score. A critical policy violation is a hard failure, not something that can be averaged away by a good writing score.

## 3. Golden datasets

A golden dataset is a versioned collection of cases with trusted expectations and metadata. Start small, then expand from real incidents and adversarial tests.

Each case should include:
- Stable case ID and task intent.
- Input and relevant conversation context.
- Reference outcome or acceptable outcome set.
- Expected/allowed tool behavior.
- Required evidence and forbidden actions.
- Risk tier and domain slice.
- Provenance, revision and dataset version.

Split by source incident, device/board, conversation or project—not merely by rows—to reduce leakage. Keep protected test cases inaccessible to the agent and training pipeline.

Include normal cases, boundary cases, tool failures, ambiguous evidence, stale specifications, prompt injection, permission denial, duplicate events and long-running workflows.

## 4. Deterministic checks and LLM judges

Prefer deterministic evaluators for:
- JSON/schema validity.
- Permission and approval invariants.
- Required evidence references.
- Exact status codes and known protocol invariants.
- Timeouts, retry limits and budget enforcement.

Use expert review for consequential technical correctness and ambiguous outcomes. LLM-as-judge can help assess qualities such as clarity or completeness, but it is a noisy measurement instrument.

Judge controls:
- Calibrate against blinded human labels.
- Test position and verbosity bias.
- Use fixed rubrics and versioned judge prompts/models.
- Report agreement and uncertainty.
- Do not let the evaluated agent grade itself without independent controls.

## 5. Offline evaluation and regression gates

An offline experiment runs a pinned agent version against a pinned dataset version. Record:
- Model/provider and model revision where available.
- System/developer prompt version.
- Tool schema and policy version.
- Retrieval corpus/index version.
- Evaluator version.
- Decoding settings and budget.
- Per-case traces, outputs and scores.

Compare candidate and baseline on the same cases. Report aggregate and slice metrics; inspect regressions rather than relying only on the mean.

Example release gates:
- Security invariant tests: 100% pass.
- Unauthorized side effects: zero.
- Required tool schema tests: 100% pass.
- Task success: no statistically meaningful regression beyond the agreed margin.
- p95 latency and cost: within service budget.
- High-risk domain slices: human sign-off.

Thresholds must be selected for the product's risk and validated on adequate samples. Do not copy these example gates blindly.

## 6. Tracing an agent

A trace represents one logical task. Spans represent nested operations.

```text
agent.run (trace_id)
  ├── planner.model_call
  ├── retrieval.search
  ├── tool.read_register_snapshot
  ├── specialist.soundwire_agent
  │    ├── model_call
  │    └── tool.lookup_spec
  ├── verifier.check_evidence
  └── response.compose
```

Useful fields:
- trace_id, span_id, parent_span_id
- workflow_id and step_id
- agent name and operation
- model/provider/version (where available)
- tool name and schema version
- start/end time, status and error type
- input/output token counts and cost estimates
- retry count, timeout and cancellation
- policy decision and evaluator version

Use OpenTelemetry-compatible semantic conventions where possible. GenAI agent and tool span conventions are still evolving; pin the convention/instrumentation version and document custom fields.

**Privacy:** Do not indiscriminately capture prompts, completions, retrieved documents, secrets or raw traces. Redact or tokenize sensitive values, restrict access, set retention limits, and support disabling content capture. Telemetry itself is a data store and part of the threat model.

## 7. Online monitoring

Production traffic usually has no trusted reference answer. Online evaluation therefore combines:
- Deterministic invariants and policy outcomes.
- Operational metrics and anomaly detection.
- User feedback and expert review.
- Sampled quality judges with spend limits.
- Incident-triggered trace review.

Sample by risk and slice, not only uniformly. Preserve enough context to investigate while minimizing sensitive payload capture. Convert reviewed failures into new offline regression cases.

## 8. Worked example: diagnose a p95 latency regression

After a new agent release:
- p50 remains stable.
- p95 rises from 8 s to 19 s.
- Tool error rate is unchanged.
- Retrieval span duration has increased.
- Prompt tokens have increased due to more retrieved history.

Trace comparison identifies context assembly as the likely contributor. A controlled experiment caps retrieved history and re-runs the same golden dataset. Accept the change only if task quality and evidence coverage remain within the release criteria while latency improves.

This is a hypothesis-driven investigation, not proof from correlation alone.

## 9. Hands-on lab

Run the standard-library evaluation harness:

```bash
cd daily-lessons/day-034
python lab.py
```

The lab:
- Defines typed cases and execution traces.
- Checks tool allowlists and argument validity.
- Detects unauthorized actions and missing evidence.
- Calculates task success, policy violations, latency percentiles and token totals.
- Compares a candidate run with a baseline.
- Emits a machine-readable JSON report.

The fixture is synthetic and deterministic. It demonstrates the evaluation mechanics; it is not a benchmark of a real LLM or production agent.

### Exercises
1. Add a new case for indirect prompt injection in retrieved text.
2. Add a device-revision mismatch check.
3. Introduce a duplicate tool call and decide whether it is safe.
4. Add per-slice success and p95 metrics.
5. Add a hard release gate for unauthorized side effects.
6. Add a confidence interval or paired bootstrap comparison for task-success deltas.
7. Redact a sensitive tool argument while retaining a stable audit reference.

## 10. Production architecture — A40: Agent Evaluation and Observability Gate

```mermaid
flowchart TD
 A[Golden dataset registry] --> B[Versioned agent under test]
 B --> C[Instrumented execution]
 C --> D[Trace and artifact store]
 C --> E[Deterministic invariant checks]
 D --> F[Trajectory evaluators]
 E --> G[Evaluation aggregator]
 F --> G
 G --> H[Slice and regression analysis]
 H --> I{Release policy}
 I -->|Fail| J[Block / investigate]
 I -->|Pass| K[Human approval for risky releases]
 K --> L[Canary deployment]
 L --> M[Online monitoring]
 M --> N[Reviewed failures become new cases]
 N --> A
```

### Seven reusable architecture patterns

| Pattern | Evaluation/observability use |
|---|---|
| Deterministic workflow | Reproducible test, score, gate and release pipeline |
| Single agent + typed tools | Instrumented baseline with bounded tools |
| Router-specialist | Route evaluation to domain-specific evaluators |
| Planner-executor-verifier | Plan tests, run them, independently verify artifacts |
| Supervisor-worker | Parallelize independent case execution within quotas |
| Event-driven | Process trace completion and evaluator results asynchronously |
| Human-in-the-loop | Adjudicate high-risk failures and approve promotion |

### Component boundaries
- Dataset registry owns cases, splits and provenance.
- Agent runtime owns execution, not its own release decision.
- Telemetry SDK/exporter owns trace emission and redaction.
- Evaluator services own deterministic or rubric-based scoring.
- Aggregator owns slice statistics and paired comparisons.
- Release controller owns hard gates and canary decisions.
- Human reviewer owns high-impact adjudication.

### State, memory and reliability
Pin dataset, agent, prompt, model, tool, policy and evaluator versions. Keep traces and workflow state separate from conversational memory. Use stable case/run IDs, idempotent evaluation jobs, bounded concurrency, timeouts, retries and resumable shards. Do not replay side-effecting production tools in an offline evaluator; use mocks or isolated fixtures.

### Security
Enforce tenant-scoped trace access, redact secrets and personal data, protect golden labels, restrict evaluator credentials, and treat trace payloads as untrusted. LLM judges must not receive credentials or permission to change release state.

### Observability, cost and latency
Measure task success, policy violations, tool correctness, evidence coverage, evaluator disagreement, p50/p95/p99 latency, tokens, tool calls, retries, queue age and cost per verified task. Use sampling and budgets for expensive judges. Preserve complete traces for high-risk events where policy permits, but minimize content capture.

**Release principle:** deterministic security and correctness gates first; quality and efficiency metrics next; human approval for consequential releases. A dashboard is not a release policy.

## Five review questions

1. Why is a final-answer score insufficient for evaluating a tool-using agent?
2. Which checks should be deterministic rather than delegated to an LLM judge?
3. Why must golden datasets be split by incident/source group?
4. What is the difference between a trace and a span, and how do parent IDs help?
5. How can production traces improve offline evaluations without leaking sensitive data or contaminating protected test sets?

## Key terminology

| Term | Meaning |
|---|---|
| Golden dataset | Versioned trusted evaluation cases |
| Trajectory | Ordered agent/model/tool execution steps |
| Trace | End-to-end record of one logical operation |
| Span | Timed operation nested in a trace |
| Evaluator | Component that assigns checks or scores |
| Slice | Meaningful subset such as device revision or risk tier |
| Regression gate | Rule preventing unacceptable degradation |
| Online evaluation | Quality monitoring on production runs |
| Cardinality | Number of distinct metric attribute combinations |
| Canary | Limited rollout used to observe a candidate safely |

## Trustworthy references

1. [OpenTelemetry GenAI agent and framework spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md) — agent, workflow and tool span conventions. These conventions are under development; verify version and instrumentation support.
2. [OpenTelemetry GenAI tool execution conventions](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md) — tool span, event and metric conventions.
3. [OpenTelemetry GenAI inference conventions](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md) — inference tracing.
4. [LangSmith evaluation concepts](https://docs.langchain.com/langsmith/evaluation-concepts) — datasets, experiments, offline and online evaluation.
5. [LangSmith evaluation types](https://docs.langchain.com/langsmith/evaluation-types) — benchmarking, regression, monitoring and evaluator approaches.
6. [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — governance, measurement and monitoring context.

## Next lesson — Session 035

**Agent Reliability Engineering: Retries, Timeouts, Circuit Breakers, Bulkheads, Rate Limits and Graceful Degradation**

We will build on Sessions 031–034 and implement a fault-tolerant agent runtime with typed failure classes, retry budgets, circuit breakers, concurrency isolation and recovery tests.
