# A36 — Distributed Inference Topology and Lifecycle Governance

**Purpose:** Govern model placement and distributed inference as a deterministic control-plane workflow, with LLM agents limited to read-only analysis and bounded experiment proposals.

## When to use
Use when a model deployment spans multiple GPUs or nodes, or when the service needs explicit data/tensor/pipeline/expert/context parallelism, distributed KV ownership, rank health and coordinated cancellation.

## Topology decision contract
Inputs:
- Model/engine/tokenizer/adapter immutable revisions
- Weight and runtime memory estimates
- KV-cache and activation/workspace headroom
- GPU count, memory, peer interconnect and network topology
- Model architecture support matrix
- Workload distribution: prompt/output lengths, concurrency and SLOs
- Cost ceiling and failure-domain constraints

Candidate strategies:
- DP replicas for independent request throughput when a replica fits.
- TP for layer/tensor sharding, usually favoring fast intra-node links.
- PP for layer partitioning across stages/nodes, with bubble and imbalance analysis.
- EP for MoE expert placement and all-to-all load analysis.
- Context/sequence parallelism for supported long-context workloads.
- Prefill/decode disaggregation only when measured phase interference justifies KV transfer and extra services.

No topology is approved from parameter count alone. Require a real runtime support check and representative benchmark.

## Reference flow

```mermaid
flowchart TD
 A[Deployment request] --> B[Typed model and workload contract]
 B --> C[Artifact/support validator]
 C --> D[Capacity and topology estimator]
 D --> E[Candidate topology benchmark]
 E --> F[Rank and KV health verifier]
 F --> G{SLO, quality and cost gates}
 G -->|Fail| H[Reject / bounded redesign]
 G -->|Pass| I[Canary deployment]
 I --> J[Human release approval]
 J --> K[Registry and rollout]
```

## Component ownership
- **Gateway:** authenticate, derive tenant identity, validate request contract.
- **Admission controller:** quotas, deadlines, priorities and overload shedding.
- **Topology router:** select only pre-approved deployments.
- **Coordinator:** rank-group lifecycle, rendezvous, readiness and shutdown.
- **Workers:** execute assigned model partitions; no global policy changes.
- **KV manager/connector:** cache allocation, ownership, transfer, reference counting and cleanup.
- **Health monitor:** rank liveness, collective timeout, node/network health.
- **Telemetry:** correlate request/trace IDs across all ranks and services.
- **Release controller:** deterministic gates plus human approval.

## Typed contracts

Request fields:
- request_id, trace_id, tenant_id (derived/authenticated, not trusted from body)
- model_revision, tokenizer_revision, adapter_revision
- prompt_token_count, max_new_tokens, deadline
- priority_class, allowed_generation_config

Topology manifest:
- topology_id, strategy, TP/PP/DP/EP/context sizes
- worker/rank membership and hardware topology
- engine compatibility and parallelism constraints
- memory reservation and KV-cache policy
- network/collective timeout policy
- rollout revision and health requirements

Rank health result:
- deployment_id, rank, worker_id, model_revision
- readiness, heartbeat age, collective status
- allocated KV blocks, memory high-water mark
- failure_code, observed_at

## State and memory
Keep agent conversation state separate from request state, rank-group state, KV ownership/transfer state and model registry. Persist durable identifiers and lifecycle transitions; do not persist raw private prompts by default. KV/prefix cache reuse requires exact model/tokenizer/adapter/position compatibility and tenant/security isolation.

## Security
- Authenticate at gateway; propagate signed workload identity.
- Allowlist model artifacts, worker peers and topology manifests.
- Encrypt inter-node traffic and KV transfer.
- Enforce quotas and budgets outside the model.
- Treat prompts, retrieved text and outputs as untrusted.
- Redact prompts and sensitive identifiers from telemetry.
- Never let an agent launch arbitrary workers, change GPU quotas or promote a topology.

## Reliability
- Bounded queue and collective deadlines.
- Propagate cancellation to all ranks and KV owners.
- Drain before rollout; require all required ranks healthy.
- Use bounded retries only for idempotent operations.
- Persist deployment/request correlation and failure reason.
- Define partial-rank failure behavior explicitly: fail fast, restart group or retry request only when safe.
- Clean orphaned cache blocks after cancellation and worker loss.

## Evaluation and observability
Benchmark identical model/data/config/workload across candidates. Track TTFT, ITL/TPOT, end-to-end p50/p95/p99, queue delay, input/output tokens/s, per-rank utilization/memory, collective duration, network bytes, KV transfer latency/failure, rank restarts, cancellations, quality and cost per successful task.

## Agent pattern mapping
- Deterministic workflow: validate → estimate → benchmark → verify → canary → approve.
- Single agent/tool use: read-only topology and benchmark inspection.
- Router-specialist: select approved workload/model deployment.
- Planner-executor-verifier: propose benchmark matrix, execute bounded runs, independently verify measurements.
- Supervisor-worker: coordinate independent benchmark workers.
- Event-driven: rank health, queue, cancellation and completion events.
- Human-in-the-loop: approve topology, capacity-policy and production rollout changes.

## Acceptance gates
1. Model/runtime supports the exact topology.
2. Every rank reports the expected model/engine revision.
3. Weight, workspace and KV memory fit with measured headroom.
4. No cache ownership/tenant isolation violations.
5. Rank failure and cancellation tests pass.
6. SLO and quality gates pass under representative load.
7. Cost per successful task is within budget.
8. Human release approval is recorded.

## Trade-offs
More parallelism may make a model fit but can increase communication and coordination overhead. DP duplicates weights but isolates requests. TP reduces per-GPU weight footprint but adds collectives. PP reduces some collective frequency but introduces pipeline bubbles. Disaggregation isolates prefill/decode resources but requires KV movement and another failure domain. Benchmark on the target hardware; never infer production speedup from a topology diagram.
