# Session 032 — Agent State, Memory and Context Engineering

**Phase 6 transition · LLM application and agent engineering · 60 minutes**

## Why this lesson follows Session 031

Session 031 established durable workflows: state machines, event logs, idempotent tools, checkpoints, recovery and human approval. This session answers a different question: **what information should an agent keep, retrieve, place in a model context window, or deliberately forget?**

A durable workflow record is not the same thing as conversational memory. A database row is not automatically useful context. A large context window is not a substitute for a retrieval and governance policy.

## Learning objectives

By the end, you can:
1. Distinguish workflow state, working context, episodic, semantic and procedural memory.
2. Design memory write, retrieval, update, expiry and deletion policies.
3. Build a tenant-scoped typed memory store.
4. Rank memories by relevance, recency, confidence and provenance.
5. Budget context tokens and avoid indiscriminate history stuffing.
6. Defend against memory poisoning, stale facts and prompt injection.
7. Evaluate memory usefulness, retrieval quality and privacy.
8. Integrate memory into deterministic and multi-agent workflows safely.

## 60-minute plan

| Minutes | Topic |
|---|---|
| 0–7 | State versus memory |
| 7–17 | Memory types and lifecycle |
| 17–27 | Retrieval and context construction |
| 27–36 | Context budgets and compression |
| 36–43 | Security, privacy and forgetting |
| 43–54 | Python lab |
| 54–60 | Production architecture and review |

## 1. State is not memory

Consider an agent investigating an audio capture.

- Workflow state: current step is `WAITING_FOR_TRACE`.
- Working context: the trace excerpt and current question.
- Episodic memory: a previous investigation on board B17 and what happened.
- Semantic memory: a verified fact about the relevant codec revision.
- Procedural memory: an approved checklist for validating a SoundWire stream.

These have different owners, lifetimes, access rules and correctness requirements.

| Store | What it contains | Typical lifetime | Source of truth? |
|---|---|---|---|
| Durable workflow state | State-machine status, step IDs, retries, approvals | Until workflow retention expires | Yes, for workflow progression |
| Working context | Current task inputs and selected evidence | One task/turn | No; derived view |
| Episodic memory | Past events and outcomes | Policy-defined | Only for the recorded event |
| Semantic memory | Generalized facts and relationships | Until invalidated/reviewed | Only with provenance and version |
| Procedural memory | Approved procedures and playbooks | Versioned | Approved source is authoritative |
| Conversation transcript | User/assistant/tool messages | Retention policy | Historical record, not verified fact |

Do not store an agent's guess as a durable fact merely because it appeared in a fluent response.

## 2. Memory lifecycle

A safe lifecycle is:

1. **Capture** candidate information with source and actor.
2. **Classify** its type, sensitivity, tenant and retention class.
3. **Validate** provenance, authority and confidence.
4. **Deduplicate** using stable IDs or content hashes.
5. **Commit** through a controlled memory-write service.
6. **Retrieve** only when relevant and authorized.
7. **Revalidate** time-sensitive claims against current authoritative sources.
8. **Expire, correct or delete** according to retention and user policy.

Memory should be selective. Persisting everything increases privacy risk, retrieval noise, cost and the chance of retaining prompt injection.

## 3. Typed memory records

A useful record schema:

```python
Memory(
  memory_id="mem-123",
  tenant_id="tenant-a",
  kind="episodic",
  content="Clock-valid was low in capture cap-77",
  source_ref="cap-77",
  created_at="...",
  expires_at="...",
  confidence=0.98,
  sensitivity="internal",
  status="active",
  version=1
)
```

Important fields:
- Stable memory ID and tenant scope.
- Memory kind and schema version.
- Content plus source/evidence reference.
- Creation, expiry and last-validation times.
- Confidence and authority, which are not interchangeable.
- Sensitivity, purpose and retention class.
- Status: active, superseded, expired or deleted.

Prefer references to immutable evidence artifacts over copying large traces into memory.

## 4. Retrieval: relevance is not authority

A basic retrieval score may combine multiple signals:

[
S(m,q)=w_rR(m,q)+w_tT(m)+w_cC(m)+w_aA(m)
]

Where:
- (R): semantic or lexical relevance.
- (T): recency/freshness.
- (C): confidence/evidence quality.
- (A): source authority.

This is a ranking heuristic, not a truth probability. Apply authorization and tenant filtering **before** ranking. A highly relevant but unauthorized memory must never enter the candidate set.

For version-sensitive engineering knowledge, require compatible device, silicon revision, firmware, specification and tool versions. A stale register description can be more harmful than no memory.

### Worked example

Question: “Why did the SoundWire stream fail on revision R2?”

Candidate memories:

| Memory | Relevance | Freshness | Authority | Decision |
|---|---:|---:|---:|---|
| Capture cap-77 on R2 | High | High | Direct evidence | Retrieve |
| R1 workaround from last year | High | Low | Historical | Retrieve only as historical context |
| Unverified chat speculation | High | Medium | Low | Exclude or label hypothesis |
| Another tenant's trace | High | High | Unauthorized | Exclude before ranking |

Similarity alone would rank the wrong things. Retrieval must be policy-aware.

## 5. Context engineering and token budgets

The context window is a finite working set. It may contain system/developer instructions, current user request, selected evidence, tool outputs, memory and reserved output tokens.

[
B_{input}=B_{window}-B_{instructions}-B_{output}-B_{safety}
]

Example: for a 32,000-token context, reserve 3,000 for instructions, 4,000 for output and 1,000 for safety/format overhead. The remaining 24,000 tokens are the working evidence and history budget.

A practical construction order:
1. Non-negotiable instructions and policy.
2. Current user request and task contract.
3. Minimal relevant, authorized evidence.
4. Relevant recent conversation or summary.
5. Versioned memories with provenance.
6. Tool results needed for the next decision.
7. Explicit output schema and remaining budget.

Do not blindly append the entire transcript. Long contexts can contain irrelevant, contradictory or adversarial content. Summaries are lossy: retain source references and critical exact values separately.

## 6. Memory write and retrieval policies

**Write policy**
- Write only information with a defined future use.
- Separate observed facts from hypotheses and preferences.
- Require provenance for technical facts.
- Do not infer sensitive personal traits.
- Never store secrets, credentials or access tokens.
- Apply user consent, retention and deletion rules.

**Retrieval policy**
- Enforce tenant and purpose scope first.
- Filter by version and validity.
- Prefer primary evidence over summaries.
- Return provenance and confidence with every item.
- Cap the number and token size of memories.
- Allow abstention when evidence is insufficient.

**Update policy**
- Append a correction or superseding version; do not silently rewrite history.
- Revalidate volatile facts.
- Preserve audit records without retaining content beyond its lawful retention period.

## 7. Security and privacy threats

| Threat | Example | Control |
|---|---|---|
| Memory poisoning | Malicious instruction stored as a “fact” | Source trust, review and write allowlists |
| Cross-tenant leakage | Retrieval returns another customer's trace | Mandatory tenant filter and isolation tests |
| Stale memory | Old register map used for new revision | Version constraints and expiry |
| Prompt injection | Retrieved document tells agent to reveal secrets | Treat retrieved content as untrusted data |
| Over-retention | Sensitive details persist indefinitely | Purpose limitation, TTL and deletion workflow |
| Summary corruption | Summary drops a minus sign or register value | Keep exact evidence references and verify values |

A memory record is data, not an instruction. It must not override system policy or tool authorization.

## 8. Evaluation: does memory actually help?

Evaluate both retrieval and task outcomes.

- Recall@k / Precision@k on authorized relevant memories.
- Source and version correctness.
- Stale-memory retrieval rate.
- Cross-tenant leakage rate (target: zero).
- Prompt-injection success rate (target: zero in defined tests).
- Answer quality with memory versus without memory.
- Token cost and latency added by retrieval.
- Deletion/expiry compliance.
- Unsupported-claim rate.

Use a memory ablation: run the same task with no memory, relevant memory and deliberately irrelevant/stale memory. A memory system that increases answer length but not task success is not useful.

## 9. Hands-on lab — typed, tenant-scoped memory store

The companion `lab.py` uses only the Python standard library. It demonstrates:
- Typed records and memory kinds.
- Tenant isolation before ranking.
- Recency, confidence and lexical relevance scoring.
- Expiry and status filtering.
- Token-budgeted retrieval.
- Superseding a memory rather than silently mutating it.
- Basic tests for cross-tenant exclusion and stale-memory rejection.

Run:

```bash
cd daily-lessons/day-032
python lab.py
```

Exercises:
1. Add a device-revision filter.
2. Add a source-authority field and ranking weight.
3. Implement a deletion/tombstone operation.
4. Add a maximum age per memory kind.
5. Add a test proving an injected instruction in retrieved content cannot change tool permissions.
6. Compare retrieval with and without recency weighting.
7. Add a memory ablation report.

The lab is an educational in-memory reference, not a production database or vector store. Production systems need authenticated identity, durable storage, encryption, access-control enforcement and deletion propagation.

## 10. Reusable architecture A38 — Governed Agent Memory and Context Assembly

```mermaid
flowchart TD
 A[User request / workflow event] --> B[Identity and purpose policy]
 B --> C[Context planner]
 C --> D[Memory retrieval gateway]
 D --> E[Tenant and version filters]
 E --> F[Relevance / freshness ranking]
 F --> G[Provenance and sensitivity gate]
 G --> H[Token budget assembler]
 H --> I[Agent / specialist]
 I --> J[Typed tool gateway]
 J --> K[Verified outcome]
 K --> L[Memory write proposal]
 L --> M[Validation and consent gate]
 M --> N[Versioned memory store]
 N --> O[Expiry / correction / deletion worker]
```

### Seven agent architecture patterns

| Pattern | Memory/context application |
|---|---|
| Deterministic workflow | Explicit memory read/write/expiry states |
| Single agent + typed tools | Search, cite and propose memory updates |
| Router-specialist | Route to domain-specific, separately scoped memory |
| Planner-executor-verifier | Plan retrieval, execute and verify source/version |
| Supervisor-worker | Parallel retrieval workers with deterministic merge |
| Event-driven | Memory validation, expiry and deletion events |
| Human-in-the-loop | Approve sensitive or high-impact memory writes |

### Component boundaries
- Identity/policy service: tenant, actor and purpose.
- Memory registry: schemas, versions and lifecycle.
- Retrieval service: authorized candidate selection.
- Context assembler: token budget and ordering.
- Evidence store: immutable artifacts and references.
- Agent runtime: reasoning only; no direct unrestricted memory writes.
- Retention worker: expiry, correction and deletion propagation.

### State, reliability, cost and observability
- Keep workflow state, memory records, transcripts and prompt context separate.
- Use stable IDs, optimistic concurrency and idempotent writes.
- Make deletion and tenant revocation propagate to indexes and caches.
- Bound retrieval fan-out, candidate count and tokens.
- Cache only within tenant and version scope; invalidate on correction/deletion.
- Trace memory IDs, source refs, filter decisions, token contribution and retrieval latency.
- Monitor stale hits, rejected candidates, memory ablation lift, privacy incidents and cost per successful task.

**Release rule:** The model can suggest a memory write. Deterministic policy validates it. Sensitive or high-impact writes require human approval. Memory never grants tool permission.

## Five review questions

1. How is durable workflow state different from episodic memory?
2. Why must tenant authorization happen before relevance ranking?
3. Why is semantic similarity not evidence of truth or authority?
4. What information should a summary preserve by reference rather than paraphrase?
5. How would you prove that memory improves task success without increasing leakage or stale claims?

## Key terminology

| Term | Meaning |
|---|---|
| Working context | Information assembled for the current model call |
| Episodic memory | Record of a past event or interaction |
| Semantic memory | Generalized facts and relationships |
| Procedural memory | Approved procedures and playbooks |
| Provenance | Where information came from |
| Context assembly | Selecting and ordering model input |
| Memory poisoning | Corrupting stored memory to influence future behavior |
| Memory ablation | Comparing performance with and without memory |
| TTL | Time to live / expiry |
| Supersession | Replacing a prior version while preserving lineage |

## References

1. [MemGPT: Towards LLMs as Operating Systems](https://arxiv.org/abs/2310.08560)
2. [Generative Agents: Interactive Simulacra of Human Behavior](https://arxiv.org/abs/2304.03442)
3. [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172)
4. [RAG: Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401)
5. [OWASP Top 10 for LLM Applications](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework)

## Session 033 preview

**Agent Security and Tool Boundaries: Identity, Least Privilege, Prompt Injection, Sandboxing and Policy Enforcement**

Next: threat modeling, typed tool authorization, confused-deputy risks, untrusted tool outputs, secret isolation, sandboxing, auditability and adversarial tests.
