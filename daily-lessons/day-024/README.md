# Session 024 — Preference Optimization and Alignment: Reward Models, Bradley–Terry and DPO

**Phase 5 — Transformers and Generative AI**  
**Duration:** 60 minutes  
**Prerequisite:** Session 023 — Instruction Tuning, Supervised Fine-Tuning and Chat Templates

## Why this lesson matters

Session 023 taught a model to imitate curated assistant demonstrations using supervised fine-tuning (SFT). SFT answers: “What is a good example response?” It does not directly teach which of two plausible responses people prefer when both are reasonable.

Preference optimization uses comparisons such as “response A is better than response B for this prompt.” This lesson connects those comparisons to reward models, the Bradley–Terry model, RLHF and Direct Preference Optimization (DPO).

**Central question:** How can a model learn from pairwise preferences without treating a single demonstration as the only correct answer?

This is a technical introduction, not a claim that preferences are objective truth or that DPO guarantees safe behavior.

## Learning objectives

By the end of the hour, you should be able to:

1. Distinguish pretraining, SFT, reward modeling and preference optimization.
2. Design a chosen/rejected preference record with a shared prompt.
3. Explain the Bradley–Terry pairwise preference model.
4. Derive the DPO loss from a KL-regularized reward objective.
5. Explain the roles of the policy, frozen reference policy and beta.
6. Compare reward-model + PPO RLHF with offline DPO.
7. Identify preference-data bias, disagreement, ties and distribution shift.
8. Implement a small pairwise reward model and DPO-style objective in PyTorch.
9. Evaluate preference accuracy, reward margin and policy drift without relying on loss alone.
10. Design a governed preference-optimization workflow with typed tools, independent evaluation and human approval.

## One-hour plan

| Time | Topic |
|---|---|
| 0–5 min | Recap: pretraining → SFT → preferences |
| 5–15 min | Pairwise data and Bradley–Terry reward modeling |
| 15–27 min | KL-regularized RLHF and DPO derivation |
| 27–35 min | DPO versus PPO, beta and failure modes |
| 35–42 min | Evaluation and preference-data governance |
| 42–54 min | PyTorch hands-on experiment |
| 54–60 min | Production architecture and review |

## 1. Where preference optimization fits

A simplified post-training path is:

~~~text
Large text corpus
      |
      v
Causal LM pretraining
      |
      v
Base model
      |
      v
Supervised Fine-Tuning (SFT)
      |
      v
Instruction-following policy
      |
      +-----------------------------+
      |                             |
      v                             v
Candidate responses          Preference comparisons
      |                             |
      +------> Human ranking <-------+
                    |
                    v
          Preference optimization
             /             \
            v               v
    Reward model + PPO      DPO
       (RLHF path)       (offline path)
            |               |
            +-------+-------+
                    v
          Independent evaluation
                    |
                    v
             Human release gate
~~~

The branches are alternatives, not mandatory sequential stages. A reward model + PPO pipeline and DPO are different ways to use preference information.

**Important distinction**

- Pretraining teaches next-token prediction over a broad corpus.
- SFT teaches the model to imitate demonstrations.
- Preference optimization teaches relative preference between candidate responses.
- Evaluation checks whether the resulting behavior is actually better on held-out tasks and safety cases.

The InstructGPT work is a widely read example of SFT followed by a reward model and PPO-based RLHF. DPO later showed how a KL-constrained preference objective can be optimized directly from pairwise data without fitting a separate reward model or running an online PPO loop during that training stage.

## 2. Preference data: chosen and rejected

For a prompt x, collect two candidate completions:

- yw: chosen / preferred response.
- yl: rejected / less-preferred response.

A simple record:

~~~json
{
  "prompt": "Explain an AXI SLVERR response.",
  "chosen": "The addressed slave accepted the transaction but reported an error response. Check the target-specific error source and transaction context.",
  "rejected": "SLVERR means the AXI link is disconnected.",
  "metadata": {
    "annotator_group": "reviewer-cohort-3",
    "rubric_version": "axi-helpfulness-v2",
    "source_group": "axi-training-example-041"
  }
}
~~~

Both candidates must answer the **same prompt under the same conversation context**. Otherwise, the comparison may measure prompt difficulty rather than response quality.

### What should a preference rubric measure?

For an engineering assistant, a rubric might separately consider:

- Technical correctness and evidence.
- Relevance to the actual question.
- Appropriate uncertainty and abstention.
- Completeness without unnecessary verbosity.
- Correct use of protocol terminology.
- Safe handling of commands and hardware actions.
- Format and tool-call contract validity.

Do not collapse every dimension into “sounds good.” A fluent but technically false answer must not win merely because it is polished.

### Preference data quality

Record the rubric version, source/prompt group, annotator cohort, timestamp, candidate model revision and adjudication status. Define how to handle:

- Ties or “equally good” answers.
- Annotator disagreement.
- Incomparable responses.
- Unsafe or policy-violating candidates.
- Duplicated prompts and near-duplicate responses.
- Missing context and ambiguous questions.

Split by prompt, conversation or source group before generating derived pairs. Do not put pairs from one prompt in both train and test: that leaks prompt-specific structure.

Human preferences are noisy, contextual and sometimes inconsistent. They represent judgments from a defined group under a defined rubric, not a universal definition of truth.

## 3. Reward modeling and Bradley–Terry

A reward model receives a prompt and a completion and produces a scalar score:

r_phi(x,y) is a real-valued reward score.

The Bradley–Terry model assumes the probability that the chosen response is preferred depends on the difference between the two reward scores:

P(yw preferred to yl | x) = sigmoid(r_phi(x,yw) - r_phi(x,yl))

where sigmoid(z) = 1 / (1 + exp(-z)).

The pairwise negative log-likelihood is:

L_RM = - mean(log sigmoid(r_phi(x,yw) - r_phi(x,yl)))

### Worked example

Suppose a reward model scores two answers:

r(x,yw) = 2.1, and r(x,yl) = 0.6.

The score difference is 1.5:

P(yw preferred to yl | x) = sigmoid(1.5) ≈ 0.818.

The model assigns about 81.8% probability to the chosen answer winning under its learned Bradley–Terry model.

This is **not** an 81.8% probability that the answer is factually correct. It is a modeled preference probability under the training labels and assumptions.

Only score differences matter in Bradley–Terry: adding the same prompt-specific constant to both candidate scores does not change the comparison probability. Reward scores are not calibrated truth or safety scores.

## 4. The classic RLHF route

A simplified reward-model RLHF pipeline:

1. Start from an SFT policy.
2. Generate multiple candidate completions for prompts.
3. Collect human rankings or pairwise comparisons.
4. Train a reward model using a pairwise objective.
5. Optimize the policy to increase reward.
6. Penalize excessive drift from the SFT reference policy, often using a KL term.
7. Evaluate the resulting policy independently.

A common conceptual objective is:

Maximize expected reward minus beta times KL(policy || reference policy).

PPO is one optimizer used in this family of methods. It introduces policy rollouts, value estimation, advantage computation and additional training machinery.

### Why the reference policy matters

The reference policy, often the SFT checkpoint, anchors the new policy. The KL penalty discourages the optimized policy from moving too far into regions where the reward model may be unreliable.

A learned reward model can be exploited: the policy may discover outputs that score highly without actually satisfying the intended human objective. This is a form of reward hacking / Goodhart's law.

## 5. Direct Preference Optimization (DPO)

DPO derives a direct policy-training objective from the KL-regularized reward formulation.

For a fixed prompt, the optimal policy for the KL-regularized reward objective has the form:

pi_star(y|x) = (1 / Z(x)) pi_ref(y|x) exp(r(x,y) / beta)

Rearranging:

r(x,y) = beta log(pi_star(y|x) / pi_ref(y|x)) + beta log Z(x)

Substitute this reward parameterization into the Bradley–Terry preference probability. The prompt-dependent normalization term Z(x) cancels when taking the difference between chosen and rejected completions.

The DPO objective becomes:

L_DPO = - mean(log sigmoid(beta * (
    log pi_theta(yw|x) - log pi_ref(yw|x)
  - log pi_theta(yl|x) + log pi_ref(yl|x)
)))

Where:

- pi_theta: trainable policy being optimized.
- pi_ref: frozen reference policy, commonly the SFT model.
- yw: chosen completion.
- yl: rejected completion.
- beta: temperature / regularization-scale hyperparameter in the DPO formulation.

**Interpretation:** Increase the chosen completion's log-probability relative to the reference more than the rejected completion's log-probability relative to the reference.

DPO does not require a separately trained scalar reward model for its standard offline objective. It still requires a reference policy or equivalent reference log-probabilities, and it still depends on the quality and coverage of preference data.

### Token log-probabilities

For a completion with tokens y1 through yT:

log pi(y|x) = sum over t of log pi(y_t | x, y_before_t).

In a real causal LM, compute completion-token log-probabilities only. The prompt is conditioning context, not part of the completion score. Apply the same tokenizer, chat template, truncation and end-token policy to policy and reference models.

Sequence length matters because summed log-probabilities naturally scale with the number of completion tokens. Do not silently switch to average-token scores unless the chosen algorithm explicitly defines that objective.

### Beta: what it does and does not mean

Beta controls the scale of the preference margin and the relationship to the reference policy in the DPO derivation. Its practical effect depends on the loss implementation, data, model and optimization settings.

Do not claim that a single beta value guarantees a fixed KL distance. Measure policy/reference divergence, chosen/rejected reward margins and task metrics on held-out data. Tune beta on validation data, never on the protected final test set.

## 6. DPO versus reward model + PPO

| Dimension | Reward model + PPO RLHF | Offline DPO |
|---|---|---|
| Separate reward model | Yes | Not required by standard DPO |
| Reference policy | Commonly used for KL control | Used in the objective |
| Online policy rollouts during optimization | Typically yes | No for standard offline DPO |
| Training complexity | Higher: reward model, rollouts, value/policy optimization | Usually simpler |
| Data | Preferences plus policy rollouts/prompts | Chosen/rejected pairs |
| Main risks | Reward hacking, PPO instability, reward-model shift | Preference-data bias, overfitting, policy drift |
| Useful when | Online feedback and reward optimization are justified | A reliable static preference dataset is available |

DPO is not automatically better. PPO/RLHF can be useful when online interaction and reward-model evaluation are part of the system. DPO is attractive when offline pairwise comparisons are available and a simpler training pipeline is desired.

Other preference methods exist, for example IPO and variants of DPO. Choose based on assumptions, data and measured outcomes rather than naming trends.

## 7. Evaluation: do not optimize one number

| Metric | What it tells you | Limitation |
|---|---|---|
| Pairwise preference accuracy | How often the preferred response is ranked higher | Depends on annotator labels and pair coverage |
| DPO loss | Fit to the pairwise objective | Can improve while real task quality worsens |
| Reward margin | Separation between chosen and rejected | Can grow through overconfidence |
| Policy/reference KL | Degree of policy drift | Not a safety metric |
| Human win rate | Preference on a held-out comparison protocol | Requires careful sampling and blinding |
| Factuality / correctness | Technical accuracy on verified tasks | Requires domain-specific evidence |
| Safety / refusal quality | Behavior on risk and abstention cases | Must be tested across slices |
| General-capability regression | Whether unrelated capabilities degraded | Depends on suite coverage |

Evaluate by domain, difficulty, response length, language, hardware family, protocol, uncertainty and safety category. Include adversarial and ambiguous cases. Keep a protected final test set and use independent reviewers for high-impact domains.

## 8. Hands-on lab — pairwise reward model and DPO in PyTorch

The lab builds a small synthetic preference task to isolate the mathematics. It is deliberately **not** a language model and does not use real human judgments.

### Experiment design

- 80 synthetic prompts.
- 4 candidate responses per prompt.
- 6 pairwise comparisons per prompt.
- 4 synthetic response features.
- No prompt appears in more than one split.
- Train: 56 prompts / 336 pairs.
- Validation: 12 prompts / 72 pairs.
- Test: 12 prompts / 72 pairs.

A hidden synthetic utility function generates noisy pairwise choices. The lab trains:
1. A linear Bradley–Terry reward model.
2. A preference policy using the DPO log-ratio objective and a frozen reference policy.

### Reference run

**Environment:** PyTorch 2.10.0 CPU, deterministic seed 24024.

| Measurement | Result |
|---|---:|
| Initial DPO test preference accuracy | 47.22% |
| Final DPO training loss | 0.3280 |
| DPO validation loss | 0.3221 |
| DPO test loss | 0.2609 |
| DPO test preference accuracy | 90.28% |
| Reward-model final training loss | 0.3248 |
| Reward-model test preference accuracy | 88.89% |
| Mean test policy KL to reference | 1.1751 |
| Mean DPO chosen/rejected reward margin | 2.0684 |
| Synthetic two-annotator disagreement | 15.83% |
| Checkpoint restore maximum parameter error | 0.0 |

The synthetic disagreement rate demonstrates that even a fixed latent preference process can produce inconsistent labels when judgments are probabilistic. Real human disagreement also reflects rubric ambiguity, context, expertise and values.

These results only validate the toy implementation and its assertions. They are not a benchmark of DPO versus RLHF, not a claim of real assistant alignment, and not a production-quality preference dataset.

### Run the lab

~~~bash
cd daily-lessons/day-024
python -m pip install -r requirements.txt
python lab.py
~~~

Use python lab.py --device cpu for the reference path. A CUDA device can be selected with python lab.py --device cuda when available.

### Exercises

1. Change beta from 0.2 to 0.05 and 0.5. Compare validation loss, test preference accuracy and measured KL.
2. Increase preference-label noise. Observe how the attainable test accuracy changes.
3. Split pairs randomly instead of by prompt, then explain why that is a leakage-prone evaluation.
4. Add ties and an explicit tie-handling policy. Do not silently turn ties into arbitrary winners.
5. Add a length feature and test whether the learned policy rewards verbosity.
6. Introduce a safety feature and a slice-specific evaluation report.
7. Compare DPO with a separately trained Bradley–Terry reward model. Explain why similar toy accuracy does not mean the methods are identical for language models.

## 9. Production agent architecture — A30

**Preference Optimization and Alignment Governance Gate**

~~~mermaid
flowchart TD
    A[Alignment objective] --> B[Read-only intake agent]
    B --> C[Typed preference-run contract]
    C --> D[Prompt and source-group split validator]
    D --> E[Preference quality / rubric review]
    E --> F[Versioned SFT and reference policy]
    F --> G[Chosen / rejected log-probability verifier]
    G --> H{Training route}
    H -->|Offline pairs| I[DPO trainer]
    H -->|Reward optimization| J[Reward model trainer]
    J --> K[PPO / RLHF controller]
    I --> L[Checkpoint and metrics]
    K --> L
    L --> M[Independent evaluation]
    M --> N[Safety, factuality and regression gates]
    N --> O{Acceptance policy}
    O -->|Reject| P[Bounded correction or stop]
    O -->|Accept| Q[Frozen candidate]
    Q --> R[Protected test evaluation]
    R --> S[Human approval]
    S --> T[Model registry]
~~~

### Seven reusable agent patterns

| Pattern | Application | Trade-off |
|---|---|---|
| Deterministic workflow | Validate pairs → freeze reference → train → evaluate | Reproducible; less flexible for exploratory review |
| Single agent + typed tools | Inspect pair statistics, metrics and run manifests | Low overhead; limited specialization |
| Router-specialist | Route data quality, reward modeling, DPO, safety and evaluation tasks | Focused expertise; needs abstention/fallback |
| Planner–executor–verifier | Plan bounded beta/seed runs and independently verify log-probability masks | Stronger controls; extra latency/state |
| Supervisor-worker | Parallel seeds, beta values and candidate configurations | Faster exploration; higher GPU cost and comparison complexity |
| Event-driven | Queue annotation batches, training jobs and checkpoint/evaluation events | Scalable; requires durable state and idempotency |
| Human-in-the-loop | Resolve ambiguous preferences, approve rubric changes and model promotion | Better accountability; adds review latency |

### Component boundaries

| Component | Owns | Must not own |
|---|---|---|
| Preference registry | Immutable prompt/chosen/rejected records and provenance | Model release |
| Annotation service | Rubrics, reviewer identity, ties and adjudication | Training data mutation after freeze |
| Split validator | Prompt/source-group separation and protected test boundary | Model selection on test labels |
| Reference-policy service | Frozen SFT revision and reference log-probabilities | Trainable policy updates |
| DPO trainer | Completion-token log-probabilities and DPO objective | Preference-label edits |
| Reward-model trainer | Bradley–Terry scores and pairwise loss | Independent acceptance decision |
| Evaluator | Preference, factuality, safety, regression and drift metrics | Candidate training |
| Agent assistant | Explain evidence and propose bounded experiments | Arbitrary code, annotation coercion or release authority |

### Typed tool contract

An illustrative request:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class PreferenceRun:
    sft_model_revision: str
    tokenizer_revision: str
    chat_template_sha256: str
    preference_manifest_sha256: str
    split_manifest_sha256: str
    objective: str             # "dpo" or "reward_model_ppo"
    beta: float
    max_prompt_tokens: int
    max_completion_tokens: int
    seed: int
    max_optimizer_steps: int
~~~

Validate identity, artifact hashes, prompt/response boundaries, allowed objective, beta bounds, token budgets, data permissions and compute quotas outside the LLM. A model-generated plan is untrusted input, not execution authority.

### State and memory boundaries

Persist:
- Preference record IDs, rubric version, annotator cohort and adjudication state.
- Prompt/source-group split manifest and dataset hash.
- SFT/reference model revision and tokenizer/template hashes.
- Chosen/rejected token masks and reference log-probabilities.
- DPO beta, loss type, optimizer/scheduler/RNG state and training step.
- Reward-model checkpoint and PPO state when using the RLHF route.
- Evaluation-suite revision, reports, approvals and artifact signatures.

Keep distinct:
1. Agent conversation and approval state.
2. Annotation and preference-data state.
3. Training checkpoint state.
4. Serving conversation and KV-cache state.

### Security and governance

- Treat prompts and candidate completions as untrusted content.
- Apply licensing, privacy, consent and retention policy before annotation/training.
- Keep reviewer identities and sensitive feedback access-controlled.
- Prevent planner/trainer workers from reading protected test labels.
- Do not let an agent alter chosen/rejected labels or rewrite a frozen dataset.
- Sandbox training; deny arbitrary shell/network access by default.
- Validate tool schemas and authorize actions outside the model.
- Require independent evaluation and human release approval.
- Never give a preference score authority to perform hardware writes, resets, firmware flashing or other high-impact actions.

### Evaluation gates

Minimum gates:
- Pair records share the same prompt and compatible conversation context.
- Prompt/source-group split integrity and duplicate checks pass.
- Chosen/rejected token boundaries and completion masks are correct.
- Reference policy is frozen and matches tokenizer/template revisions.
- DPO log-probabilities exclude prompt tokens and follow the declared sequence scoring policy.
- Held-out pairwise accuracy and reward margins are reported with slice breakdowns.
- Policy/reference KL and response-length shifts remain within review thresholds.
- Factuality, abstention, safety, prompt-injection and general-capability regressions pass.
- Checkpoint restore and deterministic evaluation checks pass.
- Protected test is opened only after candidate freeze.

Loss reduction is not sufficient evidence of alignment. Evaluate human win rates on a held-out protocol, task correctness, calibration/abstention, safety and distribution slices. Report annotator disagreement and do not present preferences as objective truth.

### Reliability, observability, cost and latency

Track:
- Preference pairs, prompt groups, tie rate and annotator disagreement.
- Chosen/rejected completion lengths and truncation rates.
- Reference and policy log-probability distributions.
- DPO loss, chosen/rejected rewards, reward margin and pairwise accuracy.
- Policy/reference KL, gradient norm and optimizer steps.
- GPU memory, tokens/sec, checkpoint size and resume count.
- Training cost per accepted candidate.
- p50/p95 evaluation and inference latency.

Use immutable run IDs, idempotent job submission, atomic checkpoints, bounded retries and cancellation. A malformed pair or mismatched tokenizer is a deterministic data/configuration error, not a transient retry.

**Release rule:** The assistant may explain evidence and propose experiments. Deterministic services own preference data, policy log-probabilities, training and evaluation. Independent verification and human approval own production promotion.

## Key terminology

- **Preference pair:** Two candidate responses to the same prompt with a chosen/rejected label.
- **Bradley–Terry model:** A probabilistic model of pairwise preference based on scalar score differences.
- **Reward model (RM):** A model that assigns a scalar score to a prompt/response.
- **RLHF:** Reinforcement learning from human feedback; often includes reward modeling and policy optimization.
- **Reference policy:** Frozen policy used as the baseline in DPO and KL-regularized optimization.
- **DPO:** Direct Preference Optimization; trains a policy directly from offline preference pairs.
- **Beta:** DPO objective scale / reference-regularization hyperparameter.
- **Reward margin:** Difference between chosen and rejected reward-like scores.
- **Policy drift:** Change in policy distribution relative to the reference.
- **Reward hacking:** Optimizing a learned score in ways that do not deliver the intended behavior.
- **Preference disagreement:** Different reviewers choosing different candidates for the same comparison.

## Five review questions

1. What assumption does the Bradley–Terry model make about pairwise preferences?
2. Why does the prompt-dependent normalization term cancel in the DPO derivation?
3. What does DPO remove from the classic reward-model + PPO pipeline, and what does it still require?
4. Why must preference data be split by prompt/source group rather than randomly by pair?
5. Why are preference accuracy, policy KL, factuality and safety all needed instead of relying on DPO loss alone?

## Recommended references

1. [Rafailov et al. — Direct Preference Optimization: Your Language Model is Secretly a Reward Model (NeurIPS 2023)](https://papers.nips.cc/paper_files/paper/2023/hash/a85b405ed65c6477a4fe8302b5e06ce7-Abstract-Conference.html)
2. [DPO original paper on arXiv](https://arxiv.org/abs/2305.18290)
3. [Ouyang et al. — Training Language Models to Follow Instructions with Human Feedback](https://arxiv.org/abs/2203.02155)
4. [Hugging Face TRL — DPO Trainer](https://huggingface.co/docs/trl/main/dpo_trainer)
5. [Christiano et al. — Deep Reinforcement Learning from Human Preferences](https://arxiv.org/abs/1706.03741)
6. [Ziegler et al. — Fine-Tuning Language Models from Human Preferences](https://arxiv.org/abs/1909.08593)

---

## Next lesson — Session 025

**Preference Data Engineering and Evaluation: Annotation Rubrics, Pairwise Ranking, RewardBench-Style Testing and Alignment Failure Analysis**

- Design reliable preference rubrics.
- Annotator agreement and disagreement.
- Pairwise versus listwise ranking.
- Ties, uncertainty and adjudication.
- Preference dataset deduplication and split design.
- Reward-model calibration and ranking metrics.
- Reward hacking and distribution shift.
- Slice-based safety and factuality evaluation.
- Build a preference-data audit and evaluator.
- Production annotation governance and reviewer workflows.
