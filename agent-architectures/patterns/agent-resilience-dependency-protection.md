# A41 — Agent Resilience and Dependency Protection

## Purpose
Provide bounded, observable execution when model providers, retrieval systems, tools, queues or specialist agents fail. Complements A37 durable workflows, A39 secure tool gateways and A40 evaluation gates.

## Architecture

~~~mermaid
flowchart TD
 A[Request / durable workflow] --> B[Deadline and budget controller]
 B --> C[Planner / router]
 C --> D[Typed tool gateway]
 D --> E[Policy and idempotency gate]
 E --> F[Bulkhead + rate limiter]
 F --> G[Circuit breaker]
 G --> H[Dependency adapter]
 H --> I[Result / typed failure]
 I --> J[Verifier]
 J --> K[Complete, partial or abstain]
 G --> L[Fallback policy]
 L --> K
 B --> M[Retry budget and cancellation]
 F --> N[Metrics and trace events]
 G --> N
 H --> N
 K --> N
~~~

## Component contracts

| Component | Owns | Must not own |
|---|---|---|
| Deadline controller | End-to-end deadline and remaining budget | Dependency health |
| Retry coordinator | Classification, attempts, jitter, aggregate budget | Tool authorization |
| Circuit breaker | Dependency health and probe admission | Business retry policy |
| Bulkhead/rate limiter | Concurrency and request admission | Semantic fallback |
| Tool adapter | Protocol mapping, idempotency and reconciliation | Policy override |
| Fallback policy | Safe reduced capability and assurance labels | Permission escalation |
| Verifier | Completion and evidence claims | Retrying side effects |
| Telemetry | Redacted events and metrics | Secrets or unrestricted payloads |

## Execution contract
1. Authenticate and authorize every tool call; revalidate on workflow resume.
2. Establish a monotonic end-to-end deadline and pass remaining time to children.
3. Classify errors. Retry only known transient failures and only when the operation is safe to repeat.
4. Use finite attempts, capped exponential backoff, jitter, server Retry-After, per-request and aggregate retry budgets.
5. Avoid nested retry multiplication. Assign one layer ownership of retries for each dependency.
6. For side effects, require receiver-side idempotency or status reconciliation before retry.
7. Apply bulkhead admission and bounded queues before expensive calls.
8. Use circuit breakers for persistent dependency failure; distinguish health failures from client errors.
9. On exhaustion, return a typed failure, safe fallback, partial result or abstention.
10. Propagate cancellation and release resources.

## State and memory
Persist workflow ID, step ID, deadline, attempt count, idempotency key, dependency classification, next retry time, partial artifacts and policy version. Breaker state may be process-local or shared; document the consistency trade-off. Do not put transient reliability state in conversational memory.

## Security and safety
Retries never bypass identity, tenant checks or approval. Reauthorize when resuming durable work. Never automatically repeat resets, writes, firmware changes or other consequential actions without idempotency/reconciliation and policy approval. Preserve provenance and label stale/partial fallback results.

## Evaluation and fault injection
Test transient and permanent errors, 429/503 with Retry-After, timeout before/after side effect, connection reset, breaker open/half-open, bulkhead saturation, queue full, cancellation and provider recovery. Assert no duplicate effect, no unbounded retry, no policy bypass and no deadline overrun.

## Observability
Emit trace/span IDs, workflow/step IDs, dependency, attempt, error class, retry delay, remaining deadline, breaker transition, bulkhead rejection, fallback type, cancellation result, tokens, cost and latency. Redact payloads and credentials.

## Trade-offs
- Retries can improve completion but add latency, spend and load.
- Breakers protect dependencies but may reject during recovery.
- Bulkheads protect critical capacity but can reduce peak utilization.
- Shared breaker state coordinates replicas but adds a dependency; local breakers isolate better but may allow more aggregate probes.
- Fallback improves availability only if reduced assurance is explicit and safety remains intact.

## Acceptance criteria
- Every workflow has a deadline and explicit budgets.
- Retries are finite, classified, jittered and observable.
- Aggregate retry load is bounded.
- Side effects are idempotent or reconciled.
- Breaker and bulkhead behavior pass fault-injection tests.
- Cancellation reaches child operations.
- Fallback never bypasses authorization or verification.
- p50/p95 latency, retry amplification and cost per verified success are reported.

## Pattern composition
A1/A2 provide deterministic steps and bounded typed tools. A3 routes around unhealthy specialists without bypassing policy. A4 budgets planner, executor and verifier phases. A5 bounds worker fan-out. A6 defines queue retry, DLQ and idempotent consumers. A7 makes approval waits durable. A37 persists retry schedules and recovery checkpoints. A39 keeps resilience wrappers behind authorization and idempotency. A40 evaluates fault scenarios and monitors runtime behavior.

## Reference implementation
See [Session 035 lab](../../daily-lessons/day-035/lab.py) and [YAML contract](../examples/agent-resilience-governance.yaml).
