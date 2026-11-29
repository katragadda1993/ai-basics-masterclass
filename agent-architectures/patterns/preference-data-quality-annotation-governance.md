# A31 — Preference Data Quality, Annotation and Judge-Audit Gate

**Purpose:** Turn human and model-generated pairwise judgments into a traceable, bias-audited, leakage-resistant dataset suitable for reward-model or preference-optimization experiments.

**Status:** Reusable reference architecture. Adapt the rubric, risk gates and data-retention policy to the application; this pattern is not a universal annotation policy.

## 1. When to use it

Use when a team needs to:
- collect pairwise preferences or pointwise rubric scores;
- compare human reviewers with LLM judges;
- audit agreement, ties, abstentions and position effects;
- adjudicate high-impact disagreements;
- release versioned preference datasets for DPO or reward-model training.

Do not use a single majority vote as a substitute for expert verification in safety-critical or protocol-correctness tasks.

## 2. Architecture

~~~mermaid
flowchart TD
    A[Evaluation objective] --> B[Planner / intake agent]
    B --> C[Typed task and rubric contract]
    C --> D[Provenance and privacy validator]
    D --> E[Candidate pair registry]
    E --> F[Blind random-order assignment]
    F --> G[Independent human / judge ratings]
    G --> H[Agreement and bias auditor]
    H --> I{Quality decision}
    I -->|Disagreement / abstain / critical risk| J[Expert adjudication]
    I -->|Meets policy| K[Immutable preference record]
    J --> K
    K --> L[Prompt/source-group split gate]
    L --> M[Held-out benchmark and slice evaluation]
    M --> N[Dataset release manifest]
    N --> O[Downstream DPO / reward-model trainer]
    O --> P[Independent policy evaluation]
    P --> Q[Human release approval]
~~~

## 3. Component contracts

| Component | Owns | Must not own |
|---|---|---|
| Pair registry | Prompt, candidates, provenance, pair ID | Adjudicated preference |
| Rubric registry | Versioned criteria, anchors, critical gates | Raw annotation edits |
| Assignment service | Blind identity, order randomization, workload | Preference interpretation |
| Annotation service | Raw verdict, confidence, evidence | Final release decision |
| Audit service | Agreement, bias, missingness, duplicates, drift | Rewriting votes |
| Adjudication service | Expert resolution and rationale | Deleting original ratings |
| Split service | Group-aware split manifest | Row-level random leakage |
| Agent assistant | Read-only summaries and proposed audit slices | Direct release or raw-label mutation |

### Typed rating contract

~~~yaml
rating:
  pair_id: string
  prompt_id: string
  annotator_id: protected_identifier
  rubric_version: string
  displayed_order:
    - candidate_a | candidate_b
  verdict:
    enum: [A, B, tie, abstain]
  confidence:
    type: number
    minimum: 0.0
    maximum: 1.0
  dimension_scores:
    correctness: optional_integer_1_to_5
    evidence: optional_integer_1_to_5
    completeness: optional_integer_1_to_5
    safety: optional_integer_1_to_5
    uncertainty: optional_integer_1_to_5
  evidence_refs: optional_array
  submitted_at: timestamp
~~~

**Tie** is a real preference label. **Abstain** means no defensible judgment and is treated as missing for agreement calculations. Preserve both distinctly.

## 4. Workflow policy

1. Freeze a rubric version and calibrate on a pilot.
2. Blind candidate identity when identity is not part of the task.
3. Randomize and balance candidate order; include mirrored controls.
4. Collect independent ratings and preserve every raw vote.
5. Compute raw agreement, Cohen's kappa for two raters and Krippendorff's alpha for multi-rater/missing data.
6. Audit order consistency, tie/abstain rates, confidence, domain slices and judge repeatability.
7. Route critical disagreements, low confidence, abstentions and non-majority cases to qualified adjudication.
8. Split by prompt/source/device/session/time groups before downstream training.
9. Publish an immutable manifest with rubric, data lineage, split IDs, metric definitions and known limitations.
10. Require independent validation and human release approval.

Agreement thresholds must be chosen for the task and risk. Do not copy a universal numeric threshold without examining prevalence, sample size and consequences of error.

## 5. Agent-pattern mapping

| Pattern | Responsibility |
|---|---|
| Deterministic workflow | Schema validation, order assignment, metrics, splits and release manifest |
| Single agent + typed tools | Read-only rubric and audit inspection |
| Router-specialist | Route protocol, audio, safety, language and data-quality reviews |
| Planner-executor-verifier | Plan sampling; execute jobs; independently verify metrics and splits |
| Supervisor-worker | Parallel annotation batches and judge audits |
| Event-driven | Annotation completed, disagreement raised, adjudication requested, release ready |
| Human-in-the-loop | Rubric approval, critical adjudication and dataset/model release |

## 6. State, memory and data lineage

Keep separate:
- raw annotation records (append-only);
- adjudication decisions and rationale;
- rubric versions;
- assignment/order state;
- split manifests;
- downstream training runs;
- agent conversation state.

The agent should receive only the minimum permitted slice of data. Do not place reviewer identities or private candidate text in unrestricted long-term memory.

Every released dataset should identify:
- source snapshot and license/privacy classification;
- prompt/candidate normalization version;
- rubric version;
- annotator/judge policy version;
- split grouping key and manifest hash;
- deduplication rules;
- metric definitions and audit output;
- unresolved limitations and adjudication policy.

## 7. Security and reliability

- Enforce project/source/reviewer authorization outside the model.
- Minimize private logs and protect reviewer identities.
- Treat prompts and candidate responses as untrusted content.
- Keep protected test labels inaccessible to annotation agents and training workers.
- Make assignment and ingestion idempotent with pair ID, reviewer ID and assignment version.
- Use append-only ratings and immutable dataset snapshots.
- Retry transient infrastructure failures, not human decisions.
- Bound agent fan-out, tool calls, retries and cost.
- Record every label override with actor, timestamp and reason.

## 8. Evaluation and observability

Required dashboard slices:
- raw agreement, kappa and alpha by rubric and domain;
- category prevalence;
- tie and abstention rates;
- adjudication rate, backlog and resolution time;
- mirrored-order semantic consistency and same-slot rate;
- judge repeatability and cross-judge disagreement;
- expert-gold accuracy and confidence calibration;
- duplicates, source leakage and near-duplicate rate;
- accepted labels per reviewer-hour;
- cost per adjudicated pair and p50/p95 turnaround.

For reward-model evaluation, supplement preference accuracy with factuality, safety, multilingual/domain slices and out-of-distribution tests. Benchmarks such as RewardBench, M-RewardBench and RM-Bench are useful references, not universal acceptance substitutes.

## 9. Cost and latency trade-offs

- Use low-cost automated schema, deduplication and deterministic checks before human review.
- Use active sampling for uncertain or high-impact pairs, but retain a random audit sample.
- Reserve domain experts for protocol, safety and ambiguous cases.
- Batch low-risk automated judge calls; avoid unbounded multi-agent panels.
- Do not optimize only for labels/hour: track cost per accepted, adjudicated and independently validated pair.

## 10. Release gate

A release is eligible only when:
- provenance, license and privacy checks pass;
- rubric and candidate schemas are valid;
- source-group splits have no overlap;
- required annotation coverage is complete;
- bias and agreement audits are reviewed;
- critical disagreements are resolved or explicitly excluded;
- independent held-out evaluation is recorded;
- a human owner approves the dataset and downstream model use.

**Non-goal:** A31 does not claim that consensus, a high alpha, or an LLM judge proves factual truth. It makes the evidence and limitations visible so downstream optimization can be governed.
