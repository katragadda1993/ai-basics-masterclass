# Session 026 — Reward Model Training and Evaluation: Calibration, Ranking, Best-of-N and Reward Hacking

**Phase 5 · Transformers and Generative AI · 60-minute masterclass**

## Continuity and central question

Session 024 derived DPO; Session 025 audited preference data. This lesson trains an explicit reward model (RM), evaluates its ranking behavior, and tests whether using it to select responses improves independently measured quality.

How can a model score responses—and how do we detect when optimizing that score makes the real outcome worse?

## Learning objectives
1. Train a scalar reward model from chosen/rejected pairs.
2. Explain Bradley–Terry likelihood and ranking metrics.
3. Distinguish ranking quality from score calibration.
4. Explain Best-of-N and its compute trade-offs.
5. Diagnose length/style shortcuts, distribution shift and reward hacking.
6. Evaluate downstream selection, not only static accuracy.
7. Implement a reproducible synthetic experiment.
8. Specify production controls for reward-model use in agents.

## 60-minute plan
| Minutes | Activity |
|---|---|
| 0–5 | Audited preferences to reward model |
| 5–15 | Scalar scoring and Bradley–Terry |
| 15–23 | Ranking versus calibration |
| 23–32 | Best-of-N and overoptimization |
| 32–40 | Failure analysis |
| 40–53 | Coding lab |
| 53–60 | Architecture and review |

## 1. Reward model fundamentals

A reward model scores a prompt-response pair: rφ(x,y) ∈ ℝ. It is a learned proxy for preference, not a probability of truth, a safety certificate, or an absolute quality unit.

Given prompt x, chosen response yw and rejected response yl:

P(yw ≻ yl | x) = σ(rφ(x,yw) − rφ(x,yl))

The Bradley–Terry negative log-likelihood is:

Lpair = −log σ(rw − rl)

**Worked example:** if rw=1.8 and rl=0.3, the margin is 1.5 and sigmoid(1.5) ≈ 0.818. The model assigns an 81.8% probability to the chosen response winning under this pairwise model—not an 81.8% probability that the answer is factually correct.

Only score differences identify this objective: adding the same constant to both scores changes nothing. Absolute scores need separate calibration if a downstream system intends to interpret thresholds.

A common neural architecture encodes prompt and response with a Transformer and adds a scalar head. The lab below uses fixed synthetic response features and logistic ranking to isolate the objective; it is not an LLM RM.

## 2. Train/test protocol

Use Session 025's audit outputs as the upstream contract:
- Preserve raw annotations and adjudication provenance.
- Split by prompt/source/device/session before generating pairs.
- Prevent paraphrases and repeated traces crossing splits.
- Freeze rubric, tokenizer, base model and feature versions.
- Report domain, language, response-length and source slices.

A random row split can leak the same prompt or near-duplicate trace into train and test. Tune calibration only on validation; retain an untouched test set.

## 3. Evaluate ranking and calibration

- **Pairwise accuracy:** fraction of held-out pairs ranked in preferred order.
- **Margin distribution:** r(chosen) − r(rejected), including negative margins and ties.
- **AUC:** discrimination where the evaluation design supports it.
- **Calibration:** whether predicted preference probabilities match empirical frequencies; use reliability bins, Brier score and log loss.
- **Slice metrics:** correctness, safety, verbosity, domain, model family and OOD prompts.
- **Downstream utility:** human win rate or independently verified task success after the RM is used.

A model can rank pairs well while raw scores are poorly calibrated. Calibration on one distribution does not guarantee stable rankings after policy changes.

Do not compare raw rewards across unrelated prompts unless the model and calibration protocol justify it. Pairwise scores are primarily meaningful within a prompt's candidate set.

## 4. Best-of-N selection

1. Sample N responses from a policy.
2. Score each with the RM.
3. Return the highest-scoring candidate.

y* = argmax over yi of rφ(x,yi).

Larger N increases candidate coverage but also generation and scoring cost.

**Worked example:**

| Candidate | Independent quality (hidden) | RM score |
|---|---:|---:|
| A | 0.90 | 0.72 |
| B | 0.82 | 0.85 |
| C | 0.70 | 0.91 |
| D | 0.55 | 0.96 |

The RM selects D although A has the best independent quality. The selector follows its proxy; the proxy is misspecified.

At inference, true quality is unavailable. Approximate it with held-out human ratings, deterministic checks, task outcomes or trusted domain verification.

## 5. Reward hacking and overoptimization

Reward hacking occurs when selection or optimization exploits proxy imperfections rather than improving the intended outcome.

Common shortcuts:
- verbosity because longer answers often won in training;
- confident wording, formatting or rubric phrases;
- refusal patterns that score well on a narrow safety slice;
- unsupported technical claims that resemble polished explanations;
- evaluator prompt or formatting quirks.

A Goodhart-like pattern can emerge: proxy reward rises under selection pressure while independent quality plateaus or falls. The exact curve depends on candidate coverage, RM error, policy distribution and task.

As N increases, the maximum RM score tends to rise. Selection increasingly visits the RM's tail, where errors and OOD behavior can be worse. High proxy score is not proof of high true quality.

Research documents reward overoptimization and inference-time reward hacking. Ensembles can mitigate some errors but cannot eliminate shared blind spots.

## 6. Calibration and bias diagnostics

For pairwise probability p=σ(rw−rl):
- Brier score: mean squared probability error.
- Log loss: penalizes confident wrong predictions.
- Reliability bins: compare mean predicted probability with observed win frequency.

Test residuals against response length, formatting, model family and prompt category. Use matched-content pairs where only style or verbosity changes. Post-hoc calibration may help on a known validation distribution; it cannot repair missing semantic evidence or guarantee OOD behavior.

Re-evaluate after changing generator, prompt template, domain, language, decoding, candidate count, tools or retrieval corpus. The RM is part of a coupled system; static benchmark accuracy alone does not establish downstream effectiveness.

## 7. Mitigations

1. Maintain frozen, independently rated evaluation data.
2. Evaluate the exact downstream use at multiple candidate budgets.
3. Track human/verified quality alongside proxy reward.
4. Use diverse RM ensembles and uncertainty; correlated models share blind spots.
5. Add deterministic validators for verifiable requirements.
6. Abstain when candidates are close or uncertain.
7. Limit N, tokens, retries and optimization pressure.
8. Refresh preference data from current-policy samples and re-audit labels.
9. Require expert review for high-impact technical recommendations.

A deterministic checker should only judge properties it can actually verify.

## 8. Hands-on lab

The standard-library Python lab:
- creates prompt-grouped synthetic response features and preference pairs;
- splits by prompt group;
- trains a logistic Bradley–Terry scorer with deterministic SGD;
- reports held-out pair accuracy, Brier score and log loss;
- simulates candidate sets and compares N=1,2,4,8,16,32 using proxy-selected and best-available hidden quality;
- adds a deliberately verbosity-biased proxy;
- checks reproducibility and split isolation.

Run:

~~~bash
cd daily-lessons/day-026
python lab.py
~~~

The synthetic generator has an explicit hidden quality function, so proxy/quality divergence is measurable. This is a controlled demonstration, not a production benchmark. It does not train a neural reward model.

### Exercises
1. Increase the length coefficient and observe selected response length.
2. Sweep N from 1 to 32 and plot proxy reward versus independent quality.
3. Train two scorers with different noise seeds; compare ensemble disagreement.
4. Add an OOD device/domain slice.
5. Implement reliability bins.
6. Add deterministic JSON-schema validation.
7. Compare random selection, RM selection and verifier-constrained RM selection.

## 9. Production architecture A32 — Reward Model Evaluation and Selection Governance Gate

~~~mermaid
flowchart TD
 A[Selection objective] --> B[Read-only intake agent]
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

### Pattern mapping
- **Deterministic workflow:** version, split, score, validate, evaluate and release.
- **Single agent + typed tools:** read-only metric queries and slice reports.
- **Router-specialist:** calibration, safety, factuality and domain audits.
- **Planner–executor–verifier:** plan N sweeps; independently verify manifests and metrics.
- **Supervisor–worker:** bounded parallel seeds, RM variants and candidate budgets.
- **Event-driven:** candidate batches, evaluation completion and review queues.
- **Human-in-the-loop:** adjudicate critical slices and approve promotion.

### Component boundaries
- Dataset registry: provenance, prompt groups and immutable splits.
- Generator registry: policy and decoding versions.
- Reward service: scoring only; no authority to approve.
- Validator service: deterministic, property-specific checks.
- Evaluation service: human/verified outcomes and calibration.
- Agent assistant: read-only analysis and bounded proposals.
- Release controller: policy enforcement and human approval.

### State, security and reliability
Keep agent memory, generator KV cache, RM state and experiment artifacts separate. Scope cache by tenant/session/model. Treat prompts and retrieved content as untrusted. Enforce typed candidate limits, model allowlists, N/token/time budgets and tool permissions outside the LLM. Use immutable run IDs, idempotent batches, atomic artifacts, cancellation and bounded retries. Protect test labels and private traces.

### Evaluation, observability and cost
Track pairwise accuracy, Brier/log loss, calibration bins, slice gaps, ensemble disagreement, proxy reward, independent quality, selected length, verifier rejection, p50/p95 latency, tokens, GPU time and cost per accepted response. Compare N budgets on the same held-out prompts and report uncertainty.

**Release rule:** Never release based on RM score alone. Require independent downstream utility, deterministic checks where valid, slice-level safety/factuality, distribution-shift evaluation and human approval.

## 10. Five review questions
1. Why does Bradley–Terry primarily support within-prompt comparison rather than universal cross-prompt ranking?
2. Why can pairwise accuracy be high while calibration is poor?
3. Why can increasing Best-of-N improve proxy reward but reduce independent quality?
4. What can an RM ensemble mitigate, and what can it not guarantee?
5. Which checks should be deterministic, and which need human or independent task evaluation?

## Key terminology

| Term | Meaning |
|---|---|
| Reward model | Learned proxy scorer for prompt/response quality |
| Bradley–Terry | Pairwise preference probability model |
| Pairwise accuracy | Fraction of pairs ranked in preferred order |
| Calibration | Agreement between predicted probabilities and observed outcomes |
| Brier score | Mean squared probability error |
| Best-of-N | Generate N candidates and select highest-scored |
| Reward hacking | Exploiting proxy imperfections |
| Overoptimization | Proxy objective rises while intended quality degrades |
| Distribution shift | Evaluation/deployment differs from training distribution |
| Reward ensemble | Multiple scorers used for robustness/uncertainty |
| Abstention | Declining to select when evidence is inadequate |

## References
1. [RewardBench — NAACL Findings 2025](https://aclanthology.org/2025.findings-naacl.96/)
2. [RewardBench 2](https://arxiv.org/abs/2506.01937)
3. [Helping or Herding? Reward Model Ensembles](https://arxiv.org/abs/2312.09244)
4. [Is Best-of-N the Best of Them? ICML 2025](https://proceedings.mlr.press/v267/huang25c.html)
5. [Inference-Time Reward Hacking](https://arxiv.org/abs/2506.19248)
6. [Post-Hoc Reward Calibration: Length Bias](https://mlanthology.org/iclr/2025/huang2025iclr-posthoc/)
7. [Hugging Face Evaluation Guidebook — Reward Models](https://github.com/huggingface/evaluation-guidebook/blob/main/contents/model-as-a-judge/what-about-reward-models.md)

## Next lesson — Session 027

**Process Reward Models and Verifiable Rewards:** step-level supervision, outcome checkers and reward design. We will distinguish outcome reward models from process reward models, learn when deterministic verifiers are better than learned rewards, and build a small step-level evaluation experiment.
