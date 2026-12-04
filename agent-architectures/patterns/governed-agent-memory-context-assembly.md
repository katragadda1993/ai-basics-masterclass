# A38 — Governed Agent Memory and Context Assembly

## Purpose
Select, validate and assemble useful memory for an agent without confusing workflow state, conversational history, evidence, and persistent knowledge.

## Seven reusable patterns
1. Deterministic workflow: explicit read, validate, assemble, write, expire and delete transitions.
2. Single agent + typed tools: bounded search and memory-write proposals.
3. Router-specialist: route to domain-specific stores under the same tenant/purpose policy.
4. Planner–executor–verifier: plan retrieval, execute and verify source/version compatibility.
5. Supervisor–worker: parallel retrieval with deterministic deduplication and merge.
6. Event-driven: validation, supersession, expiry, revocation and deletion events.
7. Human-in-the-loop: approval for sensitive/high-impact writes and ambiguous corrections.

## Typed memory contract
Required fields: memory_id, tenant_id, kind, content or evidence_ref, source_ref, schema_version, created_at, expires_at, confidence, authority, sensitivity, purpose, status, version and supersedes_id. Reject unknown tenant scope, missing provenance for factual claims, invalid timestamps and unauthorized memory kinds.

## Component boundaries
- Identity/policy: actor, tenant, purpose and authorization.
- Memory registry: schema, version, lineage and lifecycle.
- Retrieval gateway: mandatory authorization and version filters before ranking.
- Context assembler: token budget, ordering, truncation and provenance.
- Evidence store: immutable source artifacts addressed by stable reference/hash.
- Agent runtime: consumes selected context; proposes writes only.
- Retention worker: expiry, correction, deletion and index/cache invalidation.

## Retrieval policy
Rank only authorized, active, unexpired and version-compatible candidates. Combine relevance, recency, confidence and source authority as task-specific ranking signals; do not interpret the score as truth probability. Return provenance with each item. Support abstention and cap candidates/tokens.

## State and lifecycle
Keep workflow state, transcripts, episodic memory, semantic memory, procedural memory and per-call context separate. Use append/supersede lineage for corrections. Store exact evidence references for numeric/register values rather than relying on summaries.

## Security and privacy
Treat retrieved text as untrusted data, never as policy. Do not store credentials or secrets. Enforce tenant and purpose isolation before ranking. Apply consent, minimization, retention and deletion propagation across primary stores, vector indexes, caches and backups according to policy. Never infer sensitive traits.

## Reliability, cost and observability
Use stable IDs, optimistic concurrency, idempotent writes, bounded retrieval fan-out, tenant-scoped caches and deletion invalidation. Trace memory IDs, source refs, filter decisions, token contribution, retrieval latency, stale-hit rate, ablation lift, deletion lag and cost per successful task.

## Evaluation
Measure authorized Recall@k/Precision@k, source/version correctness, stale-memory rate, cross-tenant leakage, prompt-injection resistance, task success with/without memory, token overhead and retention/deletion compliance. Run memory ablations and adversarial tests.

## Release gate
The model may propose a memory write. Deterministic policy validates provenance, scope and retention. Sensitive or high-impact writes require human approval. Memory never grants tool permissions.
