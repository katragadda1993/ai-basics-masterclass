# A35 — Multi-Tenant LLM Inference Serving and KV-Cache Governance

## Intent
Provide a reusable control-plane pattern for serving autoregressive models under concurrency, latency, memory, privacy and cost constraints. The LLM/agent may request inference; deterministic serving infrastructure owns admission, scheduling, memory and model execution.

## Topology

```mermaid
flowchart TD
 A[Client / agent runtime] --> B[Identity and tenant policy]
 B --> C[Typed request validator]
 C --> D[Admission, quota and deadline controller]
 D --> E[Continuous batch scheduler]
 E --> F[Model worker]
 F --> G[KV block allocator]
 F --> H[Sampler / stop policy]
 H --> I[Streaming gateway]
 I --> A
 E --> J[Queue and scheduler telemetry]
 F --> K[Token and GPU telemetry]
 G --> L[Memory and isolation telemetry]
 D --> M[Cancellation / overload controller]
```

## Component contracts

| Component | Owns | Must not own |
|---|---|---|
| Gateway | Authentication, streaming, schema validation | GPU scheduling decisions |
| Admission controller | Tenant quotas, deadlines, overload policy | Model-generated authorization |
| Scheduler | Queue, batch composition, fairness | Changing tenant identity |
| Model worker | Forward pass and decode kernels | Cross-tenant cache selection |
| KV manager | Blocks, mappings, reclamation | Prompt interpretation |
| Sampler | Sampling parameters and stop rules | Tool permissions |
| Telemetry | Redacted metrics/traces | Unbounded raw prompt retention |
| Release controller | Model/adapter rollout approval | Self-approval by an agent |

## Typed request contract

Required fields:
- request_id (unique, idempotent)
- tenant_id (derived from authenticated identity, never trusted from body)
- model_revision and optional adapter_revision (allowlisted)
- tokenizer_revision
- input token limit and output token limit
- decoding parameters with bounded ranges
- deadline and priority class
- streaming flag
- cache policy (disabled or authorized scoped reuse)

## State boundaries

Keep conversation history, request state, scheduler queue, KV cache, prefix cache and model registry separate. Cache identity must include tenant/security scope and all model/tokenizer/adapter/position configuration that affects correctness. Cache entries must be immutable while shared; use reference counting or copy-on-write for shared prefix blocks.

## Safety and reliability invariants

1. Tenant identity is derived from authenticated credentials.
2. KV and prefix cache cannot cross unauthorized security scopes.
3. Every request has token, time, concurrency and queue budgets.
4. Cancellation releases request-owned blocks and queue reservations.
5. Model/adapter/tokenizer combinations are compatibility-checked.
6. Overload sheds or queues work predictably; it does not allocate unbounded memory.
7. Retries use idempotency keys and bounded backoff.
8. Worker draining and rollout support health checks and rollback.
9. Prompts and retrieved documents are untrusted data.
10. Agent tools cannot alter quotas, model allowlists or release policy.

## Evaluation and observability

Benchmark a matrix across prompt length, output length, concurrency, model revision and decoding mode. Report TTFT, ITL, end-to-end p50/p95/p99, queue delay, goodput, input/output tokens per second, active sequences, KV blocks, allocation failures, GPU memory high-water mark, cancellation, rejection and cost per successful task. Compare open-loop and closed-loop load tests; disclose offered load.

## Architecture pattern mapping

- Deterministic workflow: validate → admit → schedule → execute → stream → release.
- Single agent/tool use: bounded inference endpoint with typed request schema.
- Router-specialist: select an approved model by capability/latency class.
- Planner-executor-verifier: plan inference work, execute, verify response contract.
- Supervisor-worker: coordinate independent workers or offline evaluation jobs.
- Event-driven: queue arrivals, completion, cancellation and recovery.
- Human-in-the-loop: approve model/adapter rollout and exceptional quota changes.

## Failure handling

| Failure | Response |
|---|---|
| Queue deadline exceeded | Reject with retry guidance or approved lower-priority route |
| KV capacity exhausted | Backpressure or reject; never overcommit silently |
| Worker crash | Requeue only idempotent request work; recover or restart generation per policy |
| Client disconnect | Cancel generation and reclaim resources |
| Model/tokenizer mismatch | Fail closed |
| Cache scope mismatch | Do not reuse cache |
| Quantized model regression | Roll back to approved artifact |
| p95 SLO breach | Shed load or apply approved routing policy |

## Acceptance tests

- Cross-tenant cache isolation test.
- KV allocation/release and leak test.
- Cancellation and worker-crash recovery test.
- Token/deadline/quota enforcement test.
- Model/tokenizer compatibility test.
- Load test with variable prompt/output lengths.
- Quantization quality regression suite.
- Speculative decoding distribution/correctness test.
- Redaction and retention test.
- Rollback drill.

## Trade-offs

Continuous batching and paged KV management improve utilization for variable-length workloads but add scheduler and allocator complexity. Speculative decoding helps only when draft acceptance and verification economics are favorable. Quantization reduces memory but may change quality and performance. Choose using workload-specific benchmarks, not feature checklists.
