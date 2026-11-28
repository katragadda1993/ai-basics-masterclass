# A30 — Preference Optimization and Alignment Governance Gate

**Status:** reusable reference architecture  
**Related lesson:** [Session 024 — Preference Optimization and Alignment](../../daily-lessons/day-024/README.md)  
**Scope:** pairwise preference data, reward modeling, DPO, optional reward-model/PPO training, independent evaluation and governed model promotion.

## Problem

SFT teaches a model to imitate demonstrations. Preference optimization uses comparative judgments to shift model behavior toward responses reviewers prefer. This introduces new risks: noisy or inconsistent labels, prompt leakage across splits, tokenizer/reference mismatches, reward hacking, policy drift and over-optimization of a narrow rubric.

An agent may help inspect data and propose experiments. Deterministic services must own preference records, policy log-probabilities, training, evaluation and release permissions.

## Architecture

~~~mermaid
flowchart TD
    A[Alignment objective] --> B[Read-only intake agent]
    B --> C[Typed preference-run contract]
    C --> D[Prompt/source-group split validator]
    D --> E[Preference quality and rubric review]
    E --> F[Versioned SFT/reference policy]
    F --> G[Chosen/rejected log-probability verifier]
    G --> H{Training route}
    H -->|Offline preference pairs| I[DPO trainer]
    H -->|Reward optimization| J[Reward-model trainer]
    J --> K[PPO/RLHF controller]
    I --> L[Checkpoint and metrics]
    K --> L
    L --> M[Independent evaluator]
    M --> N[Safety/factuality/regression gates]
    N --> O{Acceptance policy}
    O -->|Reject| P[Bounded correction or stop]
    O -->|Accept| Q[Frozen candidate]
    Q --> R[Protected test evaluation]
    R --> S[Human approval]
    S --> T[Model registry]
~~~

## Component contracts

| Component | Owns | Must not own |
|---|---|---|
| Preference registry | Immutable prompt/chosen/rejected records and provenance | Model release |
| Annotation service | Rubrics, reviewer identity, ties and adjudication | Mutating a frozen training set |
| Split validator | Prompt/source-group separation and protected test boundary | Test-based model selection |
| Reference-policy service | Frozen SFT revision and reference log-probabilities | Trainable policy updates |
| DPO trainer | Completion-token log-probabilities and DPO objective | Preference-label edits |
| Reward-model trainer | Bradley–Terry scores and pairwise loss | Independent acceptance decision |
| Evaluator | Preference, factuality, safety, regression and drift metrics | Candidate training |
| Agent assistant | Explain evidence and propose bounded experiments | Arbitrary code, annotation coercion or release authority |

## Seven reusable agent patterns

| Pattern | Application | Trade-off |
|---|---|---|
| Deterministic workflow | Validate pairs → freeze reference → train → evaluate | Reproducible; less flexible for exploration |
| Single agent + typed tools | Inspect pair statistics, metrics and manifests | Low overhead; limited specialization |
| Router-specialist | Route data quality, reward modeling, DPO, safety and evaluation tasks | Focused expertise; needs abstention/fallback |
| Planner–executor–verifier | Plan bounded beta/seed runs and independently verify log-probability masks | Strong controls; adds latency/state |
| Supervisor-worker | Parallel seeds, beta values and configurations | Faster exploration; higher compute and comparison complexity |
| Event-driven | Queue annotation batches, training jobs and checkpoint/evaluation events | Scalable; needs durable state and idempotency |
| Human-in-the-loop | Resolve ambiguous preferences, approve rubric changes and promotion | Better accountability; adds review latency |

Prefer the simplest pattern that meets the requirement. Parallel workers need immutable manifests, isolated checkpoints, a declared candidate-selection rule and a compute budget.

## Typed tool contract

Illustrative Python schema:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class PreferenceRun:
    sft_model_revision: str
    tokenizer_revision: str
    chat_template_sha256: str
    preference_manifest_sha256: str
    split_manifest_sha256: str
    objective: str  # "dpo" or "reward_model_ppo"
    beta: float
    max_prompt_tokens: int
    max_completion_tokens: int
    seed: int
    max_optimizer_steps: int
~~~

Validate caller identity, artifact hashes, prompt/response boundaries, objective allow-list, beta bounds, token budgets, data permissions and compute quotas outside the LLM. Model-generated plans are untrusted data, not execution authority.

## State and memory boundaries

Persist:
- Preference record IDs, rubric version, annotator cohort and adjudication state.
- Prompt/source-group split manifest and dataset hash.
- SFT/reference model revision and tokenizer/template hashes.
- Chosen/rejected token masks and reference log-probabilities.
- DPO beta, loss type, optimizer/scheduler/RNG state and training step.
- Reward-model checkpoint and PPO state when using the RLHF route.
- Evaluation-suite revision, reports, approvals and artifact signatures.

Keep separate:
1. **Agent conversation/approval state:** goals, tool results and human review.
2. **Annotation state:** reviewer assignment, rubric, votes, ties and adjudication.
3. **Training state:** policy/reference checkpoints, optimizer, scheduler, RNG and step.
4. **Serving state:** conversation history and request-scoped KV cache.

A change to the tokenizer, chat template, reference policy or sequence-scoring convention requires compatibility checks and fresh evaluation.

## Security and governance

- Treat prompts and candidate completions as untrusted content.
- Apply licensing, privacy, consent and retention policy before annotation/training.
- Keep reviewer identities and sensitive feedback access-controlled.
- Prevent planners and training workers from reading protected test labels.
- Do not let an agent alter chosen/rejected labels or rewrite a frozen dataset.
- Sandbox training; deny arbitrary shell/network access by default.
- Validate tool schemas and authorize actions outside the model.
- Hash/sign artifacts and load only trusted checkpoints.
- Require independent evaluation and human release approval.
- Never give a preference score authority to perform hardware writes, resets, firmware flashing or other high-impact actions.

## Evaluation gates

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

## Reliability, observability, cost and latency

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

**Release rule:** the assistant may explain evidence and propose experiments. Deterministic services own preference data, policy log-probabilities, training and evaluation. Independent verification and human approval own production promotion.

## Example acceptance policy

A candidate is eligible for human review only when:
- Dataset and split manifests are immutable and verified.
- Reference/model/tokenizer/template compatibility checks pass.
- Training and checkpoint restoration complete.
- Preference and task metrics meet predeclared validation thresholds.
- Safety, factuality and general-capability regression tests pass.
- Policy drift and length-bias diagnostics are reviewed.
- The protected test evaluation is completed by the evaluator.
- A named reviewer approves the release record.

Thresholds must be defined for the application and measured on validation data; do not copy arbitrary universal thresholds.

## Failure modes and responses

| Failure | Detection | Response |
|---|---|---|
| Prompt leakage across splits | Group-ID overlap test | Reject manifest and rebuild split |
| Reference policy mismatch | Revision/hash check | Stop; recompute reference log-probabilities |
| Prompt tokens included in completion score | Token-mask unit test | Stop; correct mask/shift |
| Over-optimization / policy drift | KL and regression slices | Reduce update budget, retune beta, inspect data |
| Reward hacking | Human review and adversarial eval | Reject candidate; revise rubric/data |
| Annotator disagreement | Agreement and adjudication report | Clarify rubric or preserve uncertainty |
| Truncated chosen/rejected asymmetrically | Length and truncation audit | Reject or apply a documented symmetric policy |
| Checkpoint corruption | Hash and restore test | Restore last verified checkpoint |

## Example

For a silicon diagnostic assistant, compare two answers to the same SoundWire log question. The preferred answer cites the observed retry count, distinguishes evidence from hypothesis and asks for missing clock/port context. The rejected answer invents a root cause and recommends a hardware reset without authorization.

A preference pipeline can teach the model to favor evidence-grounded explanations. It cannot prove that the preferred answer is technically correct; independent protocol checks and engineering review remain necessary.

See the [Session 024 PyTorch pairwise preference lab](../../daily-lessons/day-024/lab.py) and the [example run contract](../examples/preference-optimization-run.yaml).
