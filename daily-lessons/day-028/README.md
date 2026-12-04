# Session 028 — Reasoning Search and Test-Time Compute: Beam Search, Tree Search and Verifier-Guided Exploration

**Phase 5 · Transformers and generative AI · 60 minutes**

## Continuity
Session 027 distinguished outcome reward models, process reward models and deterministic verifiers. This lesson uses those components during inference: rather than accepting the first generated path, an agent allocates a bounded compute budget to explore alternatives and verify candidates. Search is a way to spend inference-time compute, not a guarantee of correctness.

## Learning objectives
1. Explain test-time compute and why extra inference work can help.
2. Distinguish Best-of-N, beam search and Monte Carlo Tree Search (MCTS).
3. Define states, actions, transitions, terminal states and budgets.
4. Explain exploration versus exploitation in MCTS.
5. Use a PRM as a ranking heuristic without treating it as ground truth.
6. Combine search with deterministic verification.
7. Measure quality, verifier calls, latency and cost.
8. Design a production search controller with typed tools, durable state, security and human approval.

## 60-minute plan

| Minutes | Activity |
|---|---|
| 0–6 | Recap: process reward and verification |
| 6–14 | Test-time compute and search formulation |
| 14–24 | Best-of-N and beam search |
| 24–34 | Tree search and MCTS |
| 34–41 | Verifier-guided search, failure modes and budgets |
| 41–53 | Python search simulator |
| 53–60 | Production architecture and review |

## 1. Why test-time compute?
A language model normally generates one continuation autoregressively. For difficult tasks, one sampled path may make an early mistake. Test-time compute spends additional inference resources on alternatives, deeper exploration, verification or refinement.

A search problem has:
- **State:** current partial solution and relevant context.
- **Action:** a permitted next step.
- **Transition:** how the state changes after an action.
- **Terminal state:** completed answer or dead end.
- **Objective:** find a high-quality, verified solution within a resource budget.

For a silicon diagnostic agent, a state might contain a hypothesis, trace references already inspected and unresolved checks. An action could be “inspect SoundWire status” or “compare capture with the clock-validity invariant.” Actions must be typed and allow-listed; free-form text must not become executable operations.

More search helps only when useful alternatives exist and a verifier can distinguish them. It can hurt when candidates are correlated, the scoring heuristic is biased, or the budget is too small to reach useful branches.

## 2. Best-of-N: independent candidate sampling
Generate N candidates, score each and select the highest-ranked:

\[
y^*=\arg\max_{y_i\in\{y_1,\ldots,y_N\}} S(x,y_i)
\]

The score may combine a PRM, outcome reward model and deterministic checks. A hard verification failure must not be compensated by a high learned score.

**Strengths:** simple, parallelizable, easy to benchmark.
**Weaknesses:** candidates do not share partial work; cost grows with N; reward errors can be amplified by selecting the maximum; duplicates waste budget.

Use deduplication, diversity measurement, independent evaluation and a strict candidate cap.

## 3. Beam search: retain the strongest partial paths
Beam search expands active partial paths and retains the top B candidates at each depth:

\[
Beam_{t+1}=TopB\left(\bigcup_{s\in Beam_t} Expand(s)\right)
\]

B is the beam width. B=1 resembles greedy search. Larger B preserves alternatives but increases model calls, memory and scoring cost.

Beam search is useful when partial paths can be scored meaningfully. A PRM may score intermediate steps, but a locally attractive step can lead to a poor complete solution. Length normalization and diversity penalties must be validated, not assumed beneficial.

~~~mermaid
flowchart TD
 A[Initial state] --> B[Expand active paths]
 B --> C[Score partial paths]
 C --> D[Remove invalid and duplicate paths]
 D --> E[Keep top B]
 E --> F{Terminal or budget exhausted?}
 F -->|No| B
 F -->|Yes| G[Independent final verifier]
~~~

## 4. Tree search and Monte Carlo Tree Search
Tree search represents alternatives as branches. MCTS repeatedly:
1. **Selection:** traverse the existing tree using a selection rule.
2. **Expansion:** add new actions.
3. **Simulation/evaluation:** estimate the new path's value.
4. **Backpropagation:** update visit counts and value estimates along the path.

A common UCT score is:

\[
UCT(s,a)=\bar Q(s,a)+c\sqrt{\frac{\ln N(s)}{N(s,a)}}
\]

Here Q-bar is estimated value, N(s) parent visits, N(s,a) action visits and c controls exploration. The first term favors high observed value (exploitation); the second favors less-visited actions (exploration). UCT is a heuristic, not a correctness guarantee. Reward scale, branching factor, rollout policy and budget matter.

MCTS is useful when a task has a meaningful state/action model and partial outcomes can be evaluated. It is often unnecessary for simple extraction, fixed workflows or tasks where a deterministic algorithm is cheaper.

Reference: Kocsis and Szepesvári, “Bandit Based Monte-Carlo Planning” (2006), https://www.cs.utexas.edu/~shivaram/readings/b2hd-KocsisSzepesvari2006.html.

## 5. PRM-guided search and deterministic verification
A PRM can rank intermediate steps. It should guide exploration, not act as an oracle.

Safe candidate pipeline:
1. Generate a typed next-step proposal.
2. Check the action against the task contract and tool allow-list.
3. Resolve required evidence.
4. Run deterministic checks where available.
5. Use PRM scores to prioritize plausible branches.
6. Independently verify terminal candidates.
7. Return a verified result, explicit unknown or escalation.

A PRM score is a learned estimate; a deterministic verdict is a result under a versioned rule and supplied evidence; a human decision is accountable review. Do not multiply arbitrary PRM probabilities and call the result a calibrated path probability.

## 6. Worked example: diagnostic hypothesis search
A SoundWire capture shows CLOCK_VALID=0 and PORT_READY=0.

Possible branches:
- A: verify clock source, clock request and clock-valid transition.
- B: inspect port configuration and readiness prerequisites.
- C: declare the codec permanently damaged.

A safe search explores A and B as evidence-gathering paths. C is unsupported and should fail the evidence contract. The terminal answer may state that the capture establishes low clock validity and port readiness, but does not establish permanent damage; next capture the clock-request/valid transition and compare port configuration with the device-revision specification.

## 7. Search budgets and failure modes

| Failure | Control |
|---|---|
| Reward hacking | Independent terminal verifier and human audit |
| Search loops | State hashing, visited set and depth cap |
| Duplicate branches | Canonicalization and deduplication |
| Branch explosion | Width, depth, token and wall-clock budgets |
| Correlated candidates | Diversity checks and independent sampling |
| PRM miscalibration | Slice evaluation and conservative use |
| Tool side effects | Read-only search tools; approval for writes |
| Partial failure | Durable frontier and idempotent expansion |

Track verified success, quality versus generated tokens and verifier calls, unique states, invalid branch rate, p50/p95 latency, cost per verified success, human escalation and unknown rates. Compare strategies at matched budgets.

## 8. Hands-on lab: Best-of-N, beam search and UCT
Run:

~~~bash
cd daily-lessons/day-028
python lab.py
~~~

Python 3.10+, standard library only.

The simulator includes Best-of-N sampling, bounded beam search, UCT-based MCTS, a deterministic terminal verifier, expansion counters, cycle protection and fixed seeds. Its heuristic is deliberately imperfect so the highest score need not be a verified solution. This is an algorithm simulator, not an LLM benchmark or production MCTS framework.

### Exercises
1. Change beam width and compare expansions with verified success.
2. Change UCT exploration constant and observe visit distribution.
3. Add a misleading high-scoring dead end.
4. Compare methods at equal expansion budgets.
5. Add maximum-depth and wall-clock budgets.
6. Add state hashes and cycle detection.
7. Add human-review-required terminal status for ambiguous states.
8. Report cost per verified success, not just raw reward.

## 9. Production architecture A34 — Budgeted Verifier-Guided Search Controller

~~~mermaid
flowchart TD
 A[Task and evidence contract] --> B[Planner and router]
 B --> C[Typed search problem]
 C --> D[Budget and policy controller]
 D --> E[Best-of-N / Beam / MCTS]
 E --> F[Typed proposal generator]
 F --> G[Tool allow-list and evidence resolver]
 G --> H[PRM / heuristic ranker]
 H --> I[Deterministic branch checks]
 I --> J[Durable frontier and visited-state store]
 J --> E
 I --> K[Independent terminal verifier]
 K --> L{Verified?}
 L -->|Yes| M[Audited result]
 L -->|No or unknown| N[Human review or abstain]
~~~

### Seven reusable agent patterns

| Pattern | Application |
|---|---|
| Deterministic workflow | Validate contract, allocate budget, verify terminal result |
| Single agent + typed tools | One bounded search controller with read-only tools |
| Router-specialist | Route domain branches to protocol specialists |
| Planner–executor–verifier | Plan search, execute permitted actions, independently verify |
| Supervisor–worker | Parallelize independent candidate evaluations with merge rules |
| Event-driven | Queue expansions and persist completion events idempotently |
| Human-in-the-loop | Review ambiguous evidence and consequential actions |

### Component boundaries
- Planner/router defines a typed search problem; it cannot grant permissions.
- Budget controller enforces token, tool-call, depth, time and cost limits.
- Search engine owns frontier, visits, scores, deduplication and checkpointing.
- Generator proposes candidates; no direct side effects.
- Tool gateway validates identity, schema, allow-list and authorization.
- PRM/ranker supplies advisory scores with version metadata.
- Verifier independently checks terminal claims against evidence.
- Approval service controls high-impact operations.

### State and memory
Persist task/model/prompt versions, strategy parameters, random seed, frontier, visited hashes, parent/action links, evidence references, tool results, score provenance, budget consumed and terminal verdict. Keep transient model context, durable search state, retrieval memory and serving KV cache separate. Scope state by tenant, session and model version.

### Security
Treat retrieved traces and tool output as untrusted. Search workers use least-privilege, read-only tools by default. Validate typed arguments at the gateway. Do not let generated branches construct shell commands, arbitrary URLs, SQL or register writes. Require explicit human approval for hardware-changing operations.

### Reliability, evaluation, observability and cost
- Idempotency keys for expansion jobs and tool reads.
- Atomic frontier updates and recoverable checkpoints.
- Bounded retries, depth, fan-out and wall-clock time.
- Evaluate verified success at matched compute budgets.
- Record branch traces, PRM/verifier versions and evidence lineage.
- Measure tokens, GPU time, tool calls, unique states, invalid branches, p50/p95 latency and cost per verified success.
- Cancel unproductive branches early, retaining an audit trail.

**Release rule:** Search improves candidate discovery; it does not change authorization. A learned score never overrides a deterministic failure or human approval requirement.

## Five review questions
1. How does beam search differ from Best-of-N sampling?
2. In UCT, what do exploitation and exploration terms do?
3. Why should a PRM guide search rather than certify a terminal answer?
4. Why compare strategies at matched compute budgets?
5. Which components enforce tool permissions and hardware-action approval?

## Key terminology

| Term | Meaning |
|---|---|
| Test-time compute | Extra computation during inference |
| Search state | Representation of a partial solution |
| Beam width | Number of partial paths retained per depth |
| MCTS | Monte Carlo Tree Search |
| UCT | Upper Confidence bounds applied to Trees |
| Exploration | Trying less-visited alternatives |
| Exploitation | Favoring actions with high estimated value |
| Frontier | Active states waiting to be expanded |
| Deduplication | Avoiding repeated equivalent states |
| Search budget | Limits on tokens, calls, depth, time or cost |
| Verifier-guided search | Search steered by learned and/or deterministic checks |

## References
1. Kocsis & Szepesvári, [Bandit Based Monte-Carlo Planning (2006)](https://www.cs.utexas.edu/~shivaram/readings/b2hd-KocsisSzepesvari2006.html).
2. Browne et al., [A Survey of Monte Carlo Tree Search Methods](https://ieeexplore.ieee.org/document/6145622).
3. Lightman et al., [Let's Verify Step by Step](https://arxiv.org/abs/2305.20050).
4. Yao et al., [Tree of Thoughts](https://arxiv.org/abs/2305.10601).
5. Snell et al., [Scaling LLM Test-Time Compute Optimally](https://arxiv.org/abs/2408.03314).
6. OpenAI, [Learning to Reason with LLMs](https://openai.com/index/learning-to-reason-with-llms/).

## Next lesson — Session 029
**Inference Optimization and Serving Systems: KV Cache, Continuous Batching, Speculative Decoding and Throughput/Latency Trade-offs.** We will move from spending more compute to using inference compute efficiently: prefill versus decode, memory bandwidth, batching, cache reuse, quantization-aware serving and production observability.
