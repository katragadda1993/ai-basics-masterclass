# A37 — Durable Agent Workflow and Effect Governance

## Purpose
Run long-lived agent workflows safely across worker crashes, duplicate events, delayed tools and human approval waits.

## Seven patterns
1. Deterministic workflow: state transitions, timers, retries and policy gates.
2. Single agent/tool use: bounded reasoning inside one durable step.
3. Router-specialist: domain routing under one workflow identity.
4. Planner-executor-verifier: persist plan, execute a step, verify before advancing.
5. Supervisor-worker: durable child workflow IDs and bounded fan-out.
6. Event-driven: commands, events, inbox dedupe and transactional outbox.
7. Human-in-the-loop: authenticated approval wait with payload hash and expiry.

## Typed contract
Commands carry workflow_id, step_id, action_version, idempotency_key, actor, tenant, deadline, permission scope and validated payload. Results carry action_id, status, receiver receipt, evidence references and policy version. Reject unknown fields and stale revisions.

## Component ownership
- Orchestrator: state, version, deadlines, retries and timers.
- Event store: append-only facts and correlation IDs.
- Inbox/outbox: deduplication and reliable publication.
- Tool adapter: receiver-side idempotency receipts.
- Evidence store: immutable artifacts addressed by hash.
- Agent runtime: proposal and conversational context only.
- Approval service: identity, exact payload hash, expiry and decision.

## Reliability
Use optimistic concurrency or single-writer partitioning; durable checkpoints; bounded exponential backoff with jitter; leases plus fencing tokens; poison-message quarantine; cancellation and deadlines; explicit compensation or forward recovery. Replay state reducers only—never replay side effects without idempotency enforcement.

## Security
Authenticate actors and authorize every transition. Treat queue payloads, retrieved documents and tool outputs as untrusted. Scope tenant data, redact secrets/PII, encrypt in transit/at rest, and keep credentials outside model context. Approval binds exact action hash, target, environment and policy revision.

## Evaluation and observability
Test duplicate delivery, lost replies, worker crash at every boundary, stale approval, concurrent transitions, poison events and compensation failure. Measure queue age, workflow age, duplicate rate, retry rate, stuck states, approval wait, compensation failures, p50/p95 transition latency and cost per completed workflow.

## Release gate
No irreversible action without policy authorization and required human approval. A model proposal is not authorization. Verify resulting external state independently.
