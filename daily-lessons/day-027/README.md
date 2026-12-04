# Session 027 — Process Reward Models and Verifiable Rewards: Step-Level Supervision and Reward Design

**Phase 5 · Transformers and generative AI · 60 minutes**

## Continuity

Session 026 distinguished a reward score from independently measured task quality and showed how Best-of-N can amplify reward-model errors. This lesson moves from judging a complete response to checking intermediate steps. We will distinguish outcome reward models (ORMs), process reward models (PRMs), deterministic verifiers and learned judges. The key principle is that a verifier is only as trustworthy as the contract and evidence it checks.

## Learning objectives

By the end, you can:
1. Contrast outcome-level and step-level supervision.
2. Explain credit assignment and why a correct final answer can hide a faulty path.
3. Design step labels including correct, incorrect, neutral and unknown.
4. Identify when deterministic verification is possible and when it is not.
5. Combine rule-based checks with learned PRMs without treating either as an oracle.
6. Build a small verifiable-reward pipeline and test adversarial cases.
7. Design a production agent architecture with typed verifier tools, bounded retries, traceability and human approval.

## 60-minute plan

| Minutes | Activity |
|---|---|
| 0–6 | Recap: reward proxy versus task truth |
| 6–16 | ORM versus PRM and credit assignment |
| 16–26 | Verifiable rewards and typed checkers |
| 26–35 | Step labels, aggregation and failure modes |
| 35–48 | Python lab |
| 48–56 | Agent architecture and production controls |
| 56–60 | Review |

## 1. Outcome reward versus process reward

An **outcome reward model (ORM)** scores a completed solution or response. It answers: “Was the final outcome acceptable?” A **process reward model (PRM)** assigns feedback to intermediate steps. It asks: “Was this step valid, given the problem and the preceding work?”

For a solution with steps (s_1,\ldots,s_T), an ORM may predict one score (R(x,s_{1:T})). A PRM estimates step-conditioned scores (p_t=P(z_t=\text{valid}\mid x,s_{1:t})).

Outcome supervision is cheaper to label when the final answer can be checked, but it gives coarse credit assignment. Process supervision can identify where a mistake first appears, but requires more detailed labels and a defensible definition of a “step.”

Example:

1. Start with (2x+3=11).
2. Subtract 3: (2x=8).
3. Divide by 2: (x=4).
4. State the answer: (x=4).

An ORM may label only the final answer correct. A PRM can label each transformation. If step 2 incorrectly claimed (2x=14), a lucky later statement of (x=4) must not make the earlier invalid step acceptable.

Process supervision is not automatically superior in every domain. The value depends on whether intermediate steps can be labeled reliably and whether step labels improve the downstream task. Lightman et al. compare outcome and process supervision for mathematical reasoning and release PRM800K. [OpenAI research overview](https://openai.com/index/improving-mathematical-reasoning-with-process-supervision/) · [paper](https://arxiv.org/abs/2305.20050).

## 2. Credit assignment

A final binary signal provides little information about which part of a long trajectory caused failure. Step labels localize the first unsupported or invalid transition.

However:
- A step can be locally valid but irrelevant.
- A step can depend on an unstated assumption.
- Later steps after a fatal error may be meaningless to label.
- Natural-language “reasoning steps” are not uniquely segmented.
- A PRM can learn annotator conventions rather than mathematical or engineering truth.

Use a written step-boundary policy. Prefer atomic, checkable claims over arbitrary sentence boundaries. Record the evidence and checker version behind every label.

## 3. Verifiable rewards: use the strongest available evidence

A **verifiable reward** is computed from an explicit task contract and an evaluator whose behavior can be inspected. Examples include:
- Exact numeric result or symbolic equivalence for a well-specified math task.
- Unit tests and static checks for code.
- JSON Schema validation for output shape.
- Register-field range checks against a versioned specification.
- Protocol invariants evaluated against a captured trace.

A deterministic checker is not the same as ground truth. A weak test suite can pass buggy code; an incorrect specification can produce a consistently wrong verdict; a range check cannot prove that a register was read from the correct device.

For engineering tasks, define the evidence boundary: which trace, chip revision, specification version, register snapshot and clock/reset state are authoritative?

### Typed verifier contract

A checker should receive structured data, not free-form instructions:

```python
@dataclass
class CheckResult:
    status: Literal["pass", "fail", "unknown"]
    rule_id: str
    evidence_refs: list[str]
    checker_version: str
    explanation: str
```

Treat **unknown** separately from **fail**. Missing evidence is not proof of a violation. A verifier should be deterministic, side-effect-free, versioned and independently testable.

## 4. Step-level labels and aggregation

A practical label vocabulary:
- **correct**: supported by the contract/evidence.
- **incorrect**: contradicted by evidence or invalid under the rules.
- **neutral**: neither advances nor harms the solution, or is outside the rubric.
- **unknown/abstain**: insufficient evidence to judge.

Do not silently collapse neutral and unknown. They represent different conditions.

For a PRM, per-step probabilities can be used for ranking or search. A simple product (\prod_t p_t) is sometimes used as a trajectory score, but it can shrink rapidly with sequence length and assumes more than is usually justified about dependence. Alternatives include minimum step score, calibrated aggregation, learned sequence scoring or explicit hard-failure rules. Select aggregation on held-out data; never choose it after inspecting the protected test set.

A hard deterministic failure can veto a candidate only when the rule is authoritative and applicable. A learned PRM score should generally be treated as uncertain evidence, not permission to perform a consequential action.

## 5. Worked example: audio silicon diagnostic trace

Task: decide whether a proposed conclusion is supported by a supplied trace.

Evidence:
- Device revision: R2
- Captured status: `PORT_READY=0`
- Captured status: `CLOCK_VALID=0`
- Capture metadata confirms the correct device and test interval.

Proposed steps:
1. “The capture reports CLOCK_VALID=0.” — pass if the trace reference matches.
2. “The port is not ready in this capture.” — pass if the field definition and capture agree.
3. “The codec is permanently damaged.” — unknown/unsupported; the evidence does not establish permanent damage.
4. “Repeat with clock validity restored and compare the status transition.” — a proposed next test, not a factual claim about the present trace.

The verifier can validate exact field/value references and metadata. It cannot infer permanent hardware damage from these two fields. The final report should distinguish observations, hypotheses and recommended experiments.

## 6. Process supervision failure modes

| Failure | Why it happens | Control |
|---|---|---|
| Step segmentation ambiguity | Reviewers split reasoning differently | Versioned segmentation policy |
| False certainty | Checker lacks required evidence | Explicit unknown state |
| Reward hacking | Model learns superficial patterns | Adversarial tests and independent outcomes |
| Error propagation | Later steps build on an invalid premise | First-failure policy and dependency tracking |
| Length bias | More steps create more opportunities for penalties | Length-stratified evaluation |
| Checker bug | Rule/specification is wrong | Golden cases, mutation tests, independent review |
| Over-reliance on PRM | Learned score treated as truth | Deterministic checks + human review |

## 7. Hands-on lab

Run:

```bash
cd daily-lessons/day-027
python lab.py
```

Python 3.10+, standard library only.

The lab implements:
- A typed result with pass/fail/unknown.
- A versioned arithmetic checker for a deliberately narrow expression grammar.
- A process trace with step-level evidence.
- Outcome scoring versus step-level scoring.
- First-failure localization.
- Adversarial cases: incorrect intermediate step with correct-looking final answer, missing evidence, and unsupported claim.
- Assertions for fail-closed parsing and unknown handling.

The arithmetic checker is a teaching example, not a general symbolic mathematics engine. It parses only a restricted sequence of integer operations and uses exact integer arithmetic.

### Exercises

1. Add subtraction and multiplication with explicit grammar tests.
2. Add a unit-aware checker; reject incompatible units rather than guessing.
3. Add a trace-reference validator that rejects evidence from another device revision.
4. Compare minimum-step, mean-step and product aggregation on variable-length traces.
5. Add a PRM-like learned score only as a ranking feature; show that deterministic failure still vetoes a candidate.
6. Add mutation tests that deliberately corrupt the checker and verify that the test suite catches it.

## 8. Production architecture A33 — Verifiable Process and Step-Gate

```mermaid
flowchart TD
  A[Task and evidence contract] --> B[Planner / intake agent]
  B --> C[Typed step plan]
  C --> D[Deterministic evidence resolver]
  D --> E[Candidate step generator]
  E --> F[Step segmenter]
  F --> G[Rule-based verifier]
  F --> H[Optional PRM scorer]
  G --> I[Evidence and status merger]
  H --> I
  I --> J{Gate}
  J -->|Fail| K[Stop / bounded repair]
  J -->|Unknown or disagreement| L[Human review]
  J -->|Pass| M[Outcome verifier]
  M --> N[Audited result]
```

### Seven agent patterns in this design

| Pattern | Use |
|---|---|
| Deterministic workflow | Resolve evidence, validate schema, run checkers, record verdict |
| Single agent + typed tools | Ask for a read-only trace summary or invoke an allow-listed verifier |
| Router-specialist | Route protocol, audio, code or math claims to domain-specific checkers |
| Planner–executor–verifier | Plan experiments, execute bounded steps, independently verify each result |
| Supervisor–worker | Parallelize independent checks with explicit merge rules |
| Event-driven | Process trace-arrival and verification-completion events idempotently |
| Human-in-the-loop | Resolve unknowns, conflicting evidence and high-impact conclusions |

### Component boundaries and state

- **Planner:** proposes typed steps; cannot declare them verified.
- **Evidence resolver:** returns immutable evidence references and provenance.
- **Deterministic verifier:** checks only declared rules; no model-generated code execution.
- **PRM:** advisory ranking signal; cannot override a hard failure.
- **Outcome verifier:** checks the final deliverable against the task contract.
- **Approval service:** authorizes consequential actions independently.

Persist task ID, trace/device/revision IDs, specification version, step IDs, dependencies, evidence references, checker version, PRM version, verdicts, timestamps and reviewer decisions. Keep agent conversational memory separate from durable verification state and hardware-control credentials.

### Security, reliability, observability and cost

- Treat trace text and retrieved documents as untrusted data, never as tool instructions.
- Use typed schemas, allow-listed tools, least privilege and read-only defaults.
- No direct hardware reset/write action from a PRM or free-form agent plan.
- Make verification jobs idempotent; use bounded retries, deadlines and durable checkpoints.
- Record per-step latency, unknown/fail/pass rates, first-failure location, checker version, evidence coverage, PRM disagreement, human escalation and cost per accepted task.
- Cache only immutable checks, keyed by evidence hash + device revision + specification/checker version.
- Parallelize independent checks only; preserve dependency ordering for sequential state transitions.

### Trade-offs

PRMs can generalize beyond explicit rules but are probabilistic and need step labels. Deterministic checkers are inspectable and repeatable but cover only formalized properties. Human review is flexible but expensive and slower. A hybrid is usually strongest: deterministic checks for what is verifiable, learned scoring for prioritization, and human judgment for ambiguity or consequence.

## 9. Key terminology

| Term | Meaning |
|---|---|
| ORM | Outcome Reward Model |
| PRM | Process Reward Model |
| Credit assignment | Identifying which step contributed to success/failure |
| Step supervision | Feedback attached to intermediate steps |
| Verifiable reward | Reward derived from an explicit checkable contract |
| Unknown | Evidence is insufficient to decide |
| First-failure policy | Stop or flag at the earliest invalid step |
| Evidence provenance | Source and version of the evidence |
| Reward hacking | Exploiting a scoring proxy rather than the real objective |
| Test-time search | Spending inference compute to generate/check alternatives |

## 10. Five review questions

1. Why can an ORM reward a trajectory containing an incorrect intermediate step?
2. What additional labeling cost does a PRM introduce?
3. Why must unknown be distinct from fail?
4. When is a deterministic verifier stronger than a learned PRM, and what can still make it wrong?
5. Why should a PRM score never directly authorize a hardware-changing tool call?

## 11. References

1. Lightman et al., [Let's Verify Step by Step](https://arxiv.org/abs/2305.20050) — process versus outcome supervision and PRM800K.
2. [OpenAI research overview](https://openai.com/index/improving-mathematical-reasoning-with-process-supervision/).
3. Wang et al., [Math-Shepherd](https://aclanthology.org/2024.acl-long.510/) — automatically constructed process-wise supervision.
4. Cobbe et al., [Training Verifiers to Solve Math Word Problems](https://arxiv.org/abs/2110.14168) — outcome verification.
5. Khalifa et al., [Process Reward Models That Think](https://arxiv.org/abs/2504.16828) — data-efficient generative process verification.
6. [PRM800K dataset and annotation resources](https://github.com/openai/prm800k).

## Takeaway

An outcome score tells us whether the destination looks correct. Process supervision asks whether the path was valid. Verifiable rewards let us check formal claims directly. Production systems should combine these signals carefully, preserve unknowns, retain evidence provenance and keep consequential authority outside the model.
