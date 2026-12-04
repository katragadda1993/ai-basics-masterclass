# A32 — Reward Model Evaluation and Selection Governance Gate

**Purpose:** Safely evaluate and use learned reward models for response ranking, Best-of-N selection or downstream optimization without treating proxy scores as ground truth.

## Architecture

~~~mermaid
flowchart TD
 A[Objective] --> B[Read-only intake agent]
 B --> C[Typed evaluation contract]
 C --> D[Prompt/source split and provenance gate]
 D --> E[Frozen generator and RM versions]
 E --> F[Candidate generation]
 F --> G[RM scoring service]
 G --> H[Deterministic validators]
 H --> I[Uncertainty and ensemble analysis]
 I --> J[BoN budget sweep]
 J --> K[Independent human/task evaluation]
 K --> L{Quality and safety gate}
 L -->|Fail or uncertain| M[Abstain / expert review]
 L -->|Pass| N[Audited candidate]
 N --> O[Human release approval]
~~~

## Component ownership

| Component | Owns | Must not own |
|---|---|---|
| Dataset registry | Provenance, prompt/source groups, immutable splits | Release approval |
| Generator registry | Policy and decoding revisions | Preference truth |
| Reward service | Versioned scalar/pairwise scoring | Authorization or promotion |
| Validator service | Explicitly verifiable properties | Subjective quality claims |
| Evaluation service | Human/verified outcomes, calibration, slices | Training-set mutation |
| Agent assistant | Read-only reports and bounded proposals | Direct model release |
| Release controller | Policy enforcement and approvals | Model-generated authorization |

## Typed run contract

~~~yaml
run_id: rm-eval-2026-001
task: best_of_n_audit
generator:
  model_revision: immutable-model-sha
  decoding_revision: decoding-v3
reward_model:
  model_revision: immutable-rm-sha
  calibration_revision: calibration-v2
dataset:
  manifest: prompt-source-split-v1
  protected_test: true
candidate_budgets: [1, 2, 4, 8]
limits:
  max_candidates_per_prompt: 8
  max_output_tokens: 2048
  deadline_seconds: 120
evaluation:
  metrics: [pairwise_accuracy, brier, log_loss, human_win_rate, task_success]
  slices: [domain, language, response_length, safety, model_family]
release:
  require_independent_evaluation: true
  require_human_approval: true
~~~

## Required controls

### Data and state
- Split by prompt/source/device/session before pair generation.
- Freeze generator, RM, tokenizer, prompt template and decoding revisions.
- Keep agent memory, generator KV cache, RM state and experiment artifacts separate.
- Protect test labels and private traces.

### Security
- Treat prompts and retrieved documents as untrusted.
- Enforce model allowlists, tenant scopes and typed candidate limits outside the LLM.
- Never let an RM score authorize a side effect.
- Redact secrets and sensitive trace content from logs.

### Evaluation
- Report pairwise accuracy, margin distribution, Brier/log loss and calibration bins.
- Evaluate the actual downstream use at multiple N values.
- Measure human/verified quality alongside proxy reward.
- Include length/style, domain, safety, model-family and OOD slices.
- Use deterministic validators only for properties they truly establish.
- Report confidence intervals and adjudicate critical failures.

### Reliability and observability
- Immutable run IDs, idempotent candidate batches, atomic artifacts and cancellation.
- Bounded retries; do not retry a human judgment as an infrastructure failure.
- Trace candidate ID, generator/RM revisions, N, token count, score, validator result and adjudication reference.
- Track proxy reward, independent quality, score disagreement, selected length, rejection/escalation rate, p50/p95 latency and cost per accepted response.

## Agent pattern mapping

- Deterministic workflow: version → split → generate → score → validate → evaluate → release.
- Single agent + typed tools: read-only metric and slice inspection.
- Router-specialist: calibration, safety, factuality and domain audits.
- Planner–executor–verifier: bounded N sweeps with independent manifest/metric verification.
- Supervisor–worker: bounded parallel seeds, RM variants and candidate budgets.
- Event-driven: candidate batches, evaluation completion and review queues.
- Human-in-the-loop: critical-slice adjudication and release approval.

## Acceptance policy

Never release based on reward score alone. Require independent downstream utility, deterministic checks where valid, slice-level safety/factuality, distribution-shift evaluation and human approval.

## Trade-offs

- Larger N increases candidate coverage and generation/scoring cost; it can amplify tail errors.
- Ensembles expose some disagreement but correlated models share blind spots.
- Calibration helps interpret probabilities on a target distribution; it does not repair semantic misspecification.
- Deterministic verifiers are strong for narrow invariants, not broad helpfulness.
- Human review is expensive; prioritize high-risk and uncertain cases while preserving random audit coverage.
