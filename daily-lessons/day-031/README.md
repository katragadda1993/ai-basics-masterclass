# Session 031 — Distributed Systems for AI Agents: Queues, Durable Workflows, State Machines and Fault Tolerance

**60-minute lesson · Phase 6 bridge: LLM application engineering → AI agents**

Session 030 covered distributed model execution. This lesson moves up one layer: the distributed application that calls models and tools. An agent may run for hours, wait for a human, survive deploys and receive duplicate events. An in-memory loop is not enough.

## Learning objectives
- Distinguish queues, event logs and durable workflow engines.
- Explain at-most-once, at-least-once and effectively-once processing.
- Design idempotent tools and deduplication.
- Model an agent as a durable state machine.
- Recover from crashes using checkpoints and replay.
- Apply sagas/compensation and durable human approval.
- Specify production controls for security, observability, reliability and cost.

## 60-minute plan

| Minutes | Topic |
|---|---|
| 0–6 | Why agent loops fail |
| 6–15 | Queues and delivery semantics |
| 15–25 | Idempotency and state machines |
| 25–34 | Checkpoints, replay and sagas |
| 34–48 | Python fault-injection lab |
| 48–56 | Production architecture |
| 56–60 | Review |

## 1. Why a normal agent loop is insufficient

A simple loop is `observe → reason → tool → observe`. Suppose a test-submission tool accepts a silicon test job, then the agent process crashes before recording the response. Retrying blindly may submit the same test twice.

Other failures: queue redelivery, worker crash after an external effect but before acknowledgement, late human approval, concurrent workers advancing the same workflow, or a successful remote action whose response is lost.

The answer is explicit durable state, idempotency, ownership and recovery—not “retry everything”.

## 2. Queues, events and delivery semantics

A **command** asks for an action (`RunTest`). An **event** records a fact (`TestRunAccepted`). A **message queue** distributes work. An **event log** retains history for replay. A **workflow engine** persists process state, transitions, timers, retries and waits.

| Semantics | Meaning | Risk |
|---|---|---|
| At-most-once | Delivered zero or one time | Work can be lost |
| At-least-once | Redelivery is possible | Duplicates |
| Exactly-once | Scoped processing/commit guarantee | Limited to a system boundary |
| Effectively-once | At-least-once plus durable deduplication and idempotent effects | Requires end-to-end design |

Do not claim end-to-end exactly-once because a broker offers a scoped exactly-once feature. Database, broker and external tool actions are separate transaction boundaries.

## 3. Idempotency and typed tools

An operation is idempotent when repeating it has the same intended effect:

`f(f(x))=f(x)`

Use a stable key such as `workflow_id + step_id + action_version`. The receiving service must persist the key and result atomically with its own state change. A caller-side cache cannot prevent duplication if the receiver accepted the action but the reply was lost.

Example typed command:

```python
@dataclass
class SubmitTest:
    workflow_id: str
    step_id: str
    idempotency_key: str
    device_revision: str
    test_plan_id: str
```

The gateway validates schema, identity, permission scope, device revision and deadline. The model proposes arguments; deterministic code authorizes and executes them.

## 4. Durable workflow as a state machine

```text
CREATED → VALIDATED → EVIDENCE_COLLECTED
        → AWAITING_APPROVAL → EXECUTING
        → VERIFYING → COMPLETED
```

Failure paths must be explicit: `RETRY_WAIT`, `COMPENSATING`, `FAILED`, `CANCELLED`, `NEEDS_HUMAN`.

Each transition checks expected state/version, validates guards, persists new state and event atomically, and records actor, timestamp, correlation ID and policy version. Use optimistic concurrency or a single-writer partition to prevent competing transitions.

## 5. Checkpointing, replay and recovery

Persist workflow ID, state-machine version, current step, evidence references/hashes, completed action IDs, idempotency keys, tool receipts, retry counters, deadlines and approval status.

Replay reconstructs state from recorded events; it must not re-execute external side effects. Separate deterministic state reduction from effectful command dispatch. Snapshot long histories and replay only later events. Version workflow definitions and explicitly migrate in-flight workflows when required.

## 6. Sagas and compensation

A saga coordinates local transactions across systems. Example: reserve lab slot → allocate device → submit test → collect results. If submission fails, release reservations when safe.

Compensation is not always rollback: an email cannot be unsent and a hardware reset cannot be undone. Some actions need forward recovery or human intervention. Classify tools as read-only, compensatable or irreversible/safety-critical.

## 7. Human approval as durable state

```text
AWAITING_APPROVAL
  ├─ approved → EXECUTING
  ├─ rejected → CANCELLED
  └─ expired → NEEDS_HUMAN / EXPIRED
```

Bind approval to the exact action payload hash, target device, environment, policy version and expiry. A changed payload invalidates approval. Authenticate the approver and prevent replay of old approval tokens.

## 8. Worked silicon diagnostic example

A SoundWire port is not ready:
1. Create workflow; persist trace reference.
2. Validate device/firmware revision.
3. Collect register snapshots through read-only tools.
4. Planner proposes investigations.
5. Verifier checks evidence and rule versions.
6. Hardware-changing tests wait for approval.
7. Submit using receiver-enforced idempotency key.
8. Consume completion event with deduplication.
9. Verify result and close workflow.

The agent recommends; policy services authorize; deterministic tools execute; an independent verifier checks the result.

## 9. Hands-on lab: fault-tolerant workflow simulator

The standard-library Python lab demonstrates:
- Versioned state transitions and event history.
- Duplicate event delivery.
- Receiver-side idempotency receipts.
- Lost reply after remote acceptance.
- Resume without repeating the external effect.
- Payload-bound approval and invalidation after payload change.

Run:

```bash
cd daily-lessons/day-031
python lab.py
```

Expected assertions: duplicate event does not advance twice; lost reply does not submit a second remote action; stale/changed approval is rejected; illegal transition fails; replay reconstructs the same terminal state.

Exercises:
1. Inject crash before receiver commits its receipt.
2. Add optimistic concurrency.
3. Add approval expiry and late-approval tests.
4. Implement a transactional outbox simulation.
5. Add compensation failure and human escalation.
6. Persist events to SQLite.
7. Add workflow-definition migration.

This is an educational simulator, not a production workflow engine.

## 10. Production architecture A37 — Durable Agent Workflow and Effect Governance

```mermaid
flowchart TD
 A[Request / event] --> B[Auth and typed contract]
 B --> C[Workflow state machine]
 C --> D[Event log + snapshot]
 C --> E[Planner / router]
 E --> F[Policy and permission gateway]
 F --> G[Idempotent tool adapter]
 G --> H[External system]
 H --> I[Result event / inbox dedupe]
 I --> C
 C --> J{Approval required?}
 J -->|Yes| K[Durable human approval wait]
 K --> C
 C --> L[Independent verifier]
 L --> M[Terminal state / compensation]
 D --> N[Audit and observability]
```

### Seven reusable agent patterns

| Pattern | Durable-workflow application |
|---|---|
| Deterministic workflow | State transitions, timers, retries and policy gates |
| Single agent + typed tools | Bounded reasoning inside one workflow step |
| Router-specialist | Domain routing under one workflow identity |
| Planner-executor-verifier | Persist plan, execute one step, verify before advancing |
| Supervisor-worker | Durable child-workflow IDs and bounded fan-out |
| Event-driven | Queue commands, consume events and deduplicate |
| Human-in-the-loop | Authenticated approval wait with payload hash and expiry |

### Component boundaries
- Orchestrator: legal transitions, timers, retry policy and recovery.
- Event store: append-only facts and correlation metadata.
- Inbox/outbox: deduplication and reliable publication.
- Tool gateway: authorization, schema validation and idempotency.
- Agent runtime: proposes plans and typed arguments; no direct credentials.
- Verifier: independent evidence/outcome checks.
- Approval service: authenticated, payload-bound decisions.

### State and memory
Keep durable workflow state, agent conversational memory, tool receipts, evidence artifacts and inference KV cache separate. Store large traces as immutable artifacts; persist hashes and access-controlled references. Avoid secrets and unnecessary PII in event payloads.

### Security, reliability and observability
Authenticate actors and authorize every transition. Treat queue payloads, retrieved logs and tool outputs as untrusted. Use tenant-scoped IDs, encryption, retention and redaction. Use receiver-side idempotency, leases/heartbeats and fencing tokens. Bound retries with exponential backoff/jitter; distinguish transient from permanent failures. Support cancellation, deadlines, poison-message quarantine and operator replay.

Trace workflow ID, event ID, step ID, attempt, tool, policy version and model version. Measure queue age, transition latency, duplicate/retry rates, stuck workflows, approval wait, compensation failures and cost per completed workflow.

**Cost/latency:** Durable writes and verification add latency but reduce duplicate work and unsafe recovery. Batch low-risk reads; never batch across authorization or approval boundaries.

## 11. Five review questions
1. Why does at-least-once delivery require idempotent consumers?
2. Why is exactly-once not automatically end-to-end?
3. What belongs in a durable checkpoint but not conversational memory?
4. Why is saga compensation not always rollback?
5. How should approval be bound so it cannot be reused after payload changes?

## 12. Key terminology

| Term | Meaning |
|---|---|
| Command | Request for an action |
| Event | Immutable fact that something happened |
| At-least-once | Delivery may repeat |
| Idempotency key | Stable identity used to deduplicate an effect |
| Inbox/outbox | Durable message-consumption/publication records |
| Durable workflow | Persisted state machine with recovery |
| Replay | Rebuild state from recorded events |
| Saga | Multi-step process with compensating actions |
| Fencing token | Ownership token rejecting stale workers |
| Dead-letter queue | Quarantine for messages that cannot be processed |

## 13. References
1. [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
2. [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html)
3. [Saga pattern](https://microservices.io/patterns/data/saga.html)
4. [Temporal — Durable Execution](https://docs.temporal.io/)
5. [Azure Competing Consumers pattern](https://learn.microsoft.com/azure/architecture/patterns/competing-consumers)
6. [Kafka — Message delivery semantics](https://kafka.apache.org/documentation/#semantics)
7. [Designing Data-Intensive Applications](https://dataintensive.net/)

## 14. Next lesson — Session 032
**Agent State, Memory and Context Engineering:** working state vs long-term memory; episodic, semantic and procedural memory; retrieval and write policies; tenant isolation, retention and deletion; context budgeting; memory poisoning and stale facts; build a typed memory store and retrieval lab.

**Milestone: 31 sequential lessons.**
