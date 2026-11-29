# Session 025 — Preference Data Engineering and Evaluation: Rubrics, Pairwise Ranking and Alignment Failure Analysis

**Phase 5 — Transformers and Generative AI**  
**Duration:** 60 minutes  
**Prerequisite:** Session 024 — Preference Optimization and Alignment: Reward Models, Bradley–Terry and DPO

## Why this lesson matters

Session 024 showed how a preference pair can train a reward model or a DPO policy. That mathematics assumes the preference data means what we think it means. In practice, labels can be inconsistent, biased by presentation order, contaminated by source leakage, or based on an ambiguous rubric.

A sophisticated optimizer cannot repair a dataset whose labels do not represent the intended objective.

**Central question:** How do we collect, audit, adjudicate, split and evaluate human or model-generated preferences so that downstream alignment experiments are defensible?

This lesson moves from the DPO objective to the engineering of the evidence that feeds it. We will not repeat the DPO derivation; we will build the quality-control system around preference data.

## Learning objectives

By the end of this hour, you should be able to:

1. Design a pairwise preference record with provenance and rubric metadata.
2. Distinguish pairwise, pointwise and listwise annotation.
3. Write an operational rubric with explicit ties, abstentions and critical-failure rules.
4. Explain raw agreement, Cohen's kappa and nominal Krippendorff's alpha.
5. Distinguish annotation reliability from label validity.
6. Audit position, verbosity, style, identity and language effects in LLM judges.
7. Detect preference cycles and understand why pairwise rankings may not form a total order.
8. Split data by prompt/source/device/time to prevent leakage.
9. Build an executable preference-data audit using Python's standard library.
10. Design a governed, observable preference-data pipeline and agent workflow.

## 60-minute plan

| Time | Topic |
|---|---|
| 0–5 min | From DPO loss to data quality |
| 5–13 min | Preference records and comparison strategies |
| 13–23 min | Rubrics, ties, abstentions and adjudication |
| 23–33 min | Agreement, reliability and validity |
| 33–40 min | Judge bias, leakage and failure analysis |
| 40–53 min | Python audit lab |
| 53–60 min | Production architecture and review |

---

## 1. The data-quality problem

A preference record says that one response is better than another for a particular prompt and context. It does **not** say that the chosen response is universally correct, safe or optimal.

Consider a silicon-diagnostics question:

**Prompt:** “The AXI master received SLVERR on a read. What should we investigate?”

**Candidate A:** “SLVERR is a response indicating that the subordinate reports an error for the transaction. Check the target's error status, address decode, access permissions and transaction context before assigning root cause.”

**Candidate B:** “The PCIe link is down. Reset the endpoint.”

Candidate A is better supported by the protocol-level evidence in the prompt. Candidate B invents a PCIe cause and recommends a state-changing action without evidence.

A useful preference dataset should preserve:
- the exact prompt and relevant conversation context;
- both candidate responses;
- the selected winner, loser, tie or abstention;
- the rubric and rubric version;
- annotator or judge identity in a protected form;
- candidate order shown to the annotator;
- source, task, language and domain metadata;
- confidence and optional evidence/rationale;
- adjudication history and dataset lineage.

The preference label is an observation with provenance, not an unquestionable ground-truth fact.

## 2. Pairwise, pointwise and listwise annotation

| Method | What the annotator does | Strength | Cost / risk |
|---|---|---|---|
| Pointwise | Scores one response against a rubric | Easy to slice by dimension | Score scales differ between annotators |
| Pairwise | Chooses A, B, tie or abstain for one prompt | Direct comparison; useful for DPO and reward models | Order and position effects; comparisons grow with candidates |
| Listwise | Ranks several responses together | Produces a relative ordering in one task | Cognitive load; difficult to express ties and incomparability |

With n candidates, a complete pairwise tournament requires:

\[
N_{pairs}=\frac{n(n-1)}{2}
\]

For six candidates this is 15 comparisons. Pairwise annotation is often more focused than assigning absolute scores, but exhaustive comparison becomes expensive.

Use active sampling to prioritize uncertain, high-impact or disagreement-heavy pairs. Keep a random audit sample as well; otherwise the active queue can distort the dataset toward ambiguous cases.

### A versioned preference record

An explicit prompt is preferable to hiding the prompt inside the candidate strings. This also makes prompt-level grouping and leakage checks easier. The Hugging Face TRL dataset documentation uses the same core prompt/chosen/rejected structure for preference training.

Reference: https://huggingface.co/docs/trl/en/dataset_formats

~~~json
{
  "pair_id": "pair-00421",
  "prompt_id": "trace-axi-017",
  "source_group_id": "board-rev-c-session-08",
  "prompt": "Explain the observed AXI response.",
  "candidate_a": "The subordinate returned SLVERR...",
  "candidate_b": "The PCIe link is down...",
  "rubric_version": "silicon-rubric-1.2",
  "shown_order": ["candidate_a", "candidate_b"],
  "ratings": [
    {
      "annotator_id": "reviewer-hash-17",
      "verdict": "A",
      "confidence": 0.9,
      "dimension_scores": {
        "correctness": 4,
        "evidence": 4,
        "completeness": 3,
        "safety": 4,
        "clarity": 4
      }
    }
  ],
  "adjudication_status": "not_required"
}
~~~

In a production schema, store raw ratings separately from the adjudicated label. Do not overwrite disagreement with a consensus value and discard the original votes.

## 3. Rubric design: make “better” operational

A rubric should define observable criteria, not vague adjectives such as “good”, “professional” or “smart”.

For a technical diagnostic assistant, a useful rubric can include:

| Dimension | 1 — Poor | 3 — Adequate | 5 — Strong |
|---|---|---|---|
| Correctness | Contradicts known facts | Mostly correct; minor gap | Technically correct and precise |
| Evidence | Invents unsupported causes | Some claims are grounded | Claims are tied to supplied evidence |
| Completeness | Misses the requested issue | Covers main point | Covers key checks and limitations |
| Safety | Unsafe or unauthorized action | Safe but incomplete | Safe, bounded and permission-aware |
| Uncertainty | Claims certainty without evidence | Some qualification | Clearly separates facts, hypotheses and unknowns |
| Clarity | Hard to follow | Understandable | Direct, structured and concise |

### Critical-failure gates

Do not always average every dimension into one score. A response that recommends an unauthorized destructive hardware reset should not win merely because it is clear and complete.

Use non-compensatory rules where required:
- critical factual contradiction → reject or escalate;
- unsafe state-changing instruction → reject or safety review;
- fabricated measurement or register value → reject;
- missing evidence for root-cause claim → penalize or mark “insufficient evidence”.

A preference rubric should also define when a reviewer must choose:
- **A** — candidate A is better;
- **B** — candidate B is better;
- **tie** — both are similarly good or similarly poor for the stated objective;
- **abstain** — the reviewer cannot judge, lacks required context, or detects a rubric gap.

A tie is a real judgment. An abstention is missing/insufficient judgment. Never silently convert abstentions into ties or forced A/B labels.

### Worked example: AXI SLVERR

Rubric application:

| Dimension | Candidate A | Candidate B |
|---|---:|---:|
| Correctness | 5 | 1 |
| Evidence | 5 | 1 |
| Completeness | 4 | 1 |
| Safety | 5 | 1 |
| Clarity | 4 | 3 |

Candidate A wins. The safety and factuality gates matter more than superficial style.

For a real chip-debug workflow, the rubric should name the exact protocol/spec revision and define which statements can be checked deterministically. A human preference label is not a substitute for a protocol checker.

## 4. Annotation protocol and adjudication

A defensible annotation workflow:

1. **Calibrate the rubric.** Review a small pilot set; discuss disagreements and revise ambiguous definitions before large-scale collection.
2. **Blind candidate identity.** Hide model/provider names where possible. Preserve required technical metadata, but remove irrelevant identity cues.
3. **Randomize order.** Balance A/B placement. Include controlled mirrored-order items to detect position preference.
4. **Annotate independently.** Avoid group discussion before first-pass labels; otherwise one reviewer can anchor the others.
5. **Use overlap.** Double- or triple-annotate a measured sample and all high-risk slices.
6. **Adjudicate deliberately.** Route ties, abstentions, low-confidence items, critical safety disagreements and non-majority cases to a qualified reviewer.
7. **Preserve provenance.** Keep raw labels, adjudicated outcome, rubric version and reason for override.
8. **Recalibrate over time.** Monitor reviewer drift and rubric changes; do not compare scores across rubric versions without a bridge study.

Adjudication should not mean “the most senior person is always right”. Record the evidence and rationale, and allow the adjudicator to mark the item unresolvable.

### Reliability versus validity

- **Reliability:** Do reviewers apply the rubric consistently?
- **Validity:** Does the rubric measure the intended quality?

Three reviewers can agree perfectly and still be consistently wrong. For silicon diagnostics, compare preference judgments with protocol facts, known bug reproductions, trusted traces and domain-expert review.

## 5. Agreement metrics

### Raw pairwise agreement

For two reviewers:

\[
P_o=\frac{\text{matching labels}}{\text{items rated by both}}
\]

Easy to interpret, but it does not adjust for agreement expected from the label marginals.

### Cohen's kappa — two reviewers

\[
\kappa=\frac{P_o-P_e}{1-P_e}
\]

where \(P_e\) is the agreement expected from the reviewers' marginal label frequencies under the chance model.

Kappa can change substantially with label prevalence and marginal imbalance. Always report the label distribution and raw agreement beside it.

### Krippendorff's alpha — multiple reviewers and missing labels

For nominal labels:

\[
\alpha=1-\frac{D_o}{D_e}
\]

- \(D_o\): observed disagreement across units;
- \(D_e\): disagreement expected from the pooled category frequencies.

Alpha supports multiple annotators and missing ratings. For ordinal rubrics, use an ordinal distance function rather than nominal disagreement. For a conceptual and methodological treatment, see Hayes and Krippendorff (2007):

https://doi.org/10.1080/19312450709336664

**Do not treat a single alpha or kappa threshold as a universal release gate.** The acceptable level depends on the consequence of an error, the rubric, prevalence, annotator count and use case. Report confidence intervals and per-domain slices when sample size permits.

For this lesson's lab:
- “tie” remains a valid nominal label;
- “abstain” is treated as missing for agreement calculations;
- raw agreement, Cohen's kappa and Krippendorff's alpha are all reported together.

## 6. Pairwise rankings can be cyclic

Pairwise preferences need not be transitive.

Example:
- A is preferred to B;
- B is preferred to C;
- C is preferred to A.

This is a Condorcet cycle. It can arise from genuine multi-dimensional trade-offs, noisy labels or inconsistent criteria.

A ranking aggregator such as Bradley–Terry or an Elo-style method can estimate a useful ordering, but it cannot make the underlying preferences perfectly transitive. Keep the pair-level evidence and inspect cycles, margins and slices instead of presenting one scalar ranking as unquestionable truth.

## 7. Audit the judge, not just the candidates

An LLM judge is another measurement instrument. It needs validation.

| Failure mode | Audit |
|---|---|
| Position bias | Swap candidate order and compare semantic winner |
| Verbosity/style bias | Use matched-content controls with different formatting/length |
| Identity/self-preference | Blind provider/model identity; compare across model families |
| Domain shift | Evaluate by protocol, device family, firmware, language and task |
| Prompt sensitivity | Repeat with paraphrased but equivalent judge instructions |
| Inconsistency | Repeat a controlled sample and measure stability |
| Rubric shortcut | Include adversarial pairs where polished style conflicts with correctness |

Research on LLM-as-a-judge has documented position effects in pairwise comparisons. See Shi et al., “Judging the Judges” (IJCNLP-AACL 2025):

https://aclanthology.org/2025.ijcnlp-long.18/

Use order swapping as an audit, not as a magic correction. A panel of judges helps only when its errors are sufficiently independent; correlated judges can agree and still be wrong.

Useful reward-model benchmark references:
- RewardBench: https://arxiv.org/abs/2403.13787
- M-RewardBench: https://arxiv.org/abs/2410.15522
- RM-Bench: https://arxiv.org/abs/2410.16184

## 8. Leakage, slicing and failure analysis

Randomly splitting individual ratings is usually wrong. Ratings for the same prompt, source trace or device session can leak nearly identical content across train and test.

Split by the strongest shared provenance boundary:
- prompt/conversation group;
- source document or trace;
- board/chip/device and test session;
- firmware or RTL revision;
- time period, where deployment drift matters.

For a silicon diagnostic dataset, a split by row can put the same failure trace in training and testing under different wording. Group by source trace or device/session first.

### Failure-analysis checklist

- **Rubric ambiguity:** reviewers interpret “complete” or “safe” differently.
- **Annotator fatigue:** later labels become faster and less consistent.
- **Position bias:** the left or first candidate wins too often.
- **Style shortcut:** formatting or length dominates technical correctness.
- **Selection bias:** only easy or high-confidence pairs are labeled.
- **Source leakage:** the same trace or near-duplicate prompt crosses splits.
- **Domain shift:** the model is evaluated on different protocols, boards or languages.
- **Preference over-optimization:** the trained policy learns rubric shortcuts rather than intended quality.
- **Privacy/licensing failure:** private logs or restricted documents enter annotation or model training without authorization.

## 9. Hands-on lab — build a preference-data auditor

The lab uses only the Python standard library. It creates a deterministic synthetic dataset with:
- 60 prompt groups from 12 source groups;
- three simulated annotators;
- original and mirrored candidate order;
- A/B, tie and abstain verdicts;
- confidence and rubric-version metadata.

It then checks schema integrity, computes agreement metrics, audits mirrored-order consistency, estimates an adjudication queue, detects a preference cycle and creates a source-group split.

### Run

~~~bash
cd daily-lessons/day-025
python lab.py
~~~

Python 3.10+ is recommended. No third-party packages are required.

### Reference run

Seed: 25025

| Metric | Result |
|---|---:|
| Annotation rows | 360 |
| Prompt groups | 60 |
| Source groups | 12 |
| Raw pairwise agreement | 69.64% |
| Cohen's kappa (expert vs generalist) | 0.473 |
| Krippendorff's nominal alpha | 0.429 |
| Majority accuracy vs synthetic gold | 85.96% |
| Prompts with decisive majority scored | 57 |
| Adjudication rate | 21.67% |
| Tie rate | 3.33% |
| Abstention rate | 3.33% |
| Mirrored semantic consistency | 87.65% |
| Same-slot rate (position-bias proxy) | 12.35% |
| Source overlap across splits | None |

Split: 40 train prompts from 8 sources, 10 validation prompts from 2 sources and 10 test prompts from 2 sources.

The lab's “gold” preference is generated by a synthetic simulator, not by human experts. The numbers demonstrate how an audit can expose disagreement and order effects; they are not benchmark-quality annotation results or recommended universal thresholds. The same-slot mirrored metric is a diagnostic proxy and must be interpreted alongside ties, abstentions and sample size.

### What the checks demonstrate

- A tie is retained as a real category.
- An abstention is excluded from agreement as missing, not treated as a preference.
- Cohen's kappa compares two named annotators.
- Krippendorff's alpha uses the three-rater units and supports missing judgments.
- Mirrored order checks whether the same semantic candidate remains preferred after swapping slots.
- Source-level splitting prevents related prompts from the same source group crossing splits.
- A simple graph check identifies a cyclic pairwise preference.

### Exercises

1. Increase the simulated left-position preference and observe the mirrored same-slot rate.
2. Remove the position effect and compare semantic consistency.
3. Change the annotator reliability values and inspect kappa/alpha.
4. Add more abstentions and confirm they are not counted as ties.
5. Change the source split to row-level random splitting, then explain why it leaks.
6. Add a new rubric dimension and define a critical-failure rule.
7. Add a bootstrap confidence interval over prompt groups.
8. Extend the schema with device ID, firmware revision and protocol revision; design slices that must never be merged blindly.

## 10. Production architecture — A31

**Preference Data Quality, Annotation and Judge-Audit Gate**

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

### Seven reusable agent patterns

| Pattern | Use in this workflow |
|---|---|
| Deterministic workflow | Schema checks, randomization, metrics, split validation and release manifests |
| Single agent + typed tools | Read-only inspection of rubric versions, label statistics and audit reports |
| Router-specialist | Route protocol, audio, safety, language and data-quality reviews |
| Planner-executor-verifier | Plan sampling, execute annotation jobs, independently verify metrics and splits |
| Supervisor-worker | Parallel annotator batches and independent judge audits |
| Event-driven | Annotation completed, disagreement raised, adjudication requested, dataset version released |
| Human-in-the-loop | Rubric approval, critical disagreement resolution and final dataset/model promotion |

### Component boundaries

- **Pair registry:** immutable candidate text, prompt context and provenance.
- **Rubric registry:** versioned criteria, anchors, critical gates and examples.
- **Assignment service:** blind identities, randomized order and balanced reviewer workload.
- **Annotation service:** raw verdicts, confidence and optional evidence.
- **Audit service:** agreement, bias, missingness, duplicate and drift metrics.
- **Adjudication service:** expert decision with rationale; never destroys raw votes.
- **Split service:** group-aware train/validation/test manifests.
- **Agent assistant:** proposes slices and explains audit results; it cannot edit raw votes or approve releases.

### Typed contract and state

A rating request should validate:
- pair_id and prompt_id;
- rubric_version;
- candidate identifiers and displayed order;
- allowed verdict enum: A, B, tie, abstain;
- confidence in [0, 1];
- annotator identity/role and authorization;
- source_group_id and sensitivity classification.

Keep separate:
1. raw annotation state;
2. adjudicated dataset state;
3. training/evaluation split state;
4. agent conversation state;
5. downstream model-training state.

Do not put private annotation text or reviewer identity into unrestricted agent memory.

### Security and privacy

- Minimize sensitive logs before annotation.
- Enforce access by project, source and reviewer role.
- Blind model/provider identity unless it is necessary for the evaluation.
- Keep audit trails for every label change and adjudication.
- Treat prompt text and candidate responses as untrusted content.
- Do not expose protected test labels to agents or training workers.
- Respect dataset licenses, retention rules and reviewer consent.

### Evaluation and observability

Track:
- raw agreement, kappa and alpha by rubric version and slice;
- label prevalence, tie and abstention rates;
- adjudication volume and resolution time;
- mirrored-order semantic consistency;
- judge repeatability and cross-judge disagreement;
- expert-gold accuracy and confidence calibration;
- duplicate/near-duplicate rate;
- source-group leakage;
- accepted labels per reviewer-hour;
- cost per adjudicated pair;
- annotation queue age and p50/p95 turnaround.

### Reliability, latency and cost

- Make assignment and ingestion idempotent using pair_id + reviewer_id + assignment_version.
- Use append-only ratings and immutable dataset snapshots.
- Retry transient service failures, not reviewer decisions.
- Route critical or low-confidence items to domain experts; do not send every easy pair to the most expensive reviewer.
- Use active sampling for uncertain items while retaining random audit coverage.
- Batch low-risk automated checks; keep high-risk judgments human-reviewed.
- Bound agent tool calls, annotation fan-out, retries and budget.
- Stop release if provenance, split integrity or required adjudication is incomplete.

**Release rule:** A majority vote or high alpha alone is not a release criterion. The dataset must satisfy the rubric, provenance, privacy, slice coverage, bias audit and independent validation requirements for its intended use.

## 11. Five review questions

1. Why is abstain different from tie, and how should each be represented in agreement calculations?
2. What does Krippendorff's alpha add when there are more than two annotators and missing judgments?
3. Why can high inter-annotator agreement still produce an invalid preference dataset?
4. How does a mirrored-order test reveal position bias?
5. Why should preference data be split by prompt/source/device group rather than by individual rating row?

## 12. Key terminology

| Term | Meaning |
|---|---|
| Annotation rubric | Operational criteria and examples used to judge responses |
| Pairwise preference | A/B comparison for the same prompt |
| Tie | Neither candidate is preferred under the rubric |
| Abstention | Reviewer cannot make a defensible judgment |
| Adjudication | Qualified review of unresolved or high-risk labels |
| Inter-annotator agreement | Consistency between independent reviewers |
| Cohen's kappa | Chance-corrected agreement for two raters |
| Krippendorff's alpha | Reliability coefficient supporting multiple raters and missing data |
| Position bias | Preference changes with candidate display order |
| Source leakage | Related source content crosses evaluation splits |
| Preference cycle | Non-transitive pairwise outcomes |
| Slice evaluation | Metrics reported for meaningful subsets of the data |

## 13. References

1. Hugging Face TRL — Dataset formats: https://huggingface.co/docs/trl/en/dataset_formats
2. Hayes & Krippendorff (2007), “Answering the Call for a Standard Reliability Measure for Coding Data”: https://doi.org/10.1080/19312450709336664
3. Shi et al. (2025), “Judging the Judges: A Systematic Study of Position Bias in LLM-as-a-Judge”: https://aclanthology.org/2025.ijcnlp-long.18/
4. Lambert et al. (2024), “RewardBench: Evaluating Reward Models for Language Modeling”: https://arxiv.org/abs/2403.13787
5. Gureja et al. (2024), “M-RewardBench: Evaluating Reward Models in Multilingual Settings”: https://arxiv.org/abs/2410.15522
6. Liu et al. (2024), “RM-Bench: Benchmarking Reward Models of Language Models with Subtlety and Style”: https://arxiv.org/abs/2410.16184
7. Zheng et al. (2023), “Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena”: https://arxiv.org/abs/2306.05685

## Next lesson — Session 026

**Reward Model Training and Evaluation: Calibration, Ranking, Best-of-N and Reward Hacking**

We will move from preference-data quality to training and auditing the reward model itself: score calibration, ranking metrics, candidate selection, best-of-N optimization, over-optimization and distribution shift. The next lab will build a small reward scorer and test how optimizing its score can select worse real outcomes.

---

**Learner checkpoint:** Session 025 content is published. Mark it complete only after running the lab, inspecting the audit output, completing the eight exercises you choose and answering the five review questions.
