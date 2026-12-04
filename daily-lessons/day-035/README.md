# Session 035 — Agent Reliability Engineering

**Phase 6 · LLM application and agent engineering · 60 minutes**

Session 034 taught us to evaluate trajectories and observe real executions. This lesson turns those measurements into runtime resilience: what happens when a model provider times out, a tool returns 429, a queue stalls, or a dependency remains unavailable?

**Core principle:** retries alone are not reliability. Reliability requires bounded work, explicit deadlines, safe effects, isolation, recovery and observable degradation.

## Learning objectives
1. Classify transient, permanent, overload and ambiguous failures.
2. Design finite retries with exponential backoff and jitter.
3. Propagate end-to-end deadlines and cancellation.
4. Explain retry budgets and retry amplification.
5. Implement circuit breakers and bulkheads.
6. Apply rate limits and concurrency controls.
7. Design graceful degradation.
8. Test recovery through deterministic fault injection.
9. Integrate resilience into agent architectures.
10. Measure reliability, latency and cost per successful task.

## 60-minute plan

| Time | Topic |
|---|---|
| 0–6 | Failure taxonomy and SLOs |
| 6–15 | Timeouts, deadlines and cancellation |
| 15–24 | Retry, backoff, jitter and budgets |
| 24–33 | Circuit breakers, bulkheads and rate limits |
| 33–41 | Graceful degradation |
| 41–53 | Python fault-injection lab |
| 53–60 | Production architecture and review |

## 1. Failure taxonomy: do not retry everything

| Failure | Example | Typical handling |
|---|---|---|
| Transient | Connection reset | Bounded retry if safe |
| Timeout | Provider did not respond | Cancel; retry only if deadline and effect semantics allow |
| Overload | HTTP 429 / 503 | Respect Retry-After; throttle |
| Permanent client error | Invalid schema / 400 | Do not retry unchanged request |
| Authorization | 401 / 403 | Do not retry |
| Dependency outage | Repeated connection failures | Circuit breaker, fallback or fail fast |
| Ambiguous side effect | Request may have completed but reply was lost | Reconcile by idempotency key |
| Model quality failure | Unsupported diagnosis | Verify, abstain or route to human; transport retry will not fix quality |

A timeout is not proof that the remote operation did not happen. This matters for tool-using agents.

## 2. Timeouts, deadlines and cancellation

A timeout bounds one operation. A deadline bounds the whole task.

Suppose an agent has a 20-second end-to-end deadline. Retrieval consumes 7 seconds. A diagnostic tool may receive at most 8 seconds, reserving 5 seconds for verification and response.

Use: remaining budget = absolute deadline minus monotonic current time.

Before starting a child operation:
- Check that remaining time is positive.
- Set its timeout no greater than remaining time.
- Propagate cancellation to model calls, tools and worker tasks.
- Stop optional work when the deadline is near.
- Release permits, sockets and temporary resources on cancellation.

Use a monotonic clock for elapsed-time decisions; wall clocks can jump. A timed-out parent that leaves workers running still consumes resources and may create late side effects.

## 3. Retry with exponential backoff and jitter

For retry attempt k, a capped exponential delay is:

$$d_k = min(d_max, d_0 × 2^k)$$

Full jitter samples uniformly from zero to that delay. Jitter prevents many clients retrying in lockstep after a shared outage.

A retry policy needs:
- Explicit retryable error classes.
- Maximum attempts and total retry time.
- Per-attempt timeout and end-to-end deadline.
- Jitter, maximum delay and retry budget.
- Idempotency requirements.
- Respect for server Retry-After instructions.

Do not retry validation errors, permission denials or known permanent failures. Do not stack independent retry loops at every layer: three attempts in an agent, SDK and gateway can multiply downstream requests.

### Retry budget

Per-request limits do not protect a dependency from thousands of callers each retrying twice. A process- or service-level retry budget caps aggregate retry load. When exhausted, fail fast or degrade rather than adding load to an overloaded dependency.

For side-effecting tools, retries require receiver-side idempotency or a status-query/reconciliation protocol. Session 031's inbox/outbox and idempotency work remains the foundation.

Microsoft's transient-fault guidance recommends bounded retries, exponential backoff, jitter, retry budgets and avoiding duplicated retry layers. [Reference](https://learn.microsoft.com/en-us/azure/architecture/best-practices/transient-faults).

## 4. Circuit breaker

A circuit breaker stops calls to a dependency that is likely unhealthy.

- **Closed:** calls flow; failures are measured.
- **Open:** calls fail fast during a cooldown.
- **Half-open:** allow a small number of probes.
- **Recovery:** close after successful probes; reopen on failure.

Retry asks whether one transient failure may succeed soon. Circuit breaker protects the system when repeated calls are unlikely to succeed.

Do not count every error equally. A malformed request or permission denial should not normally trip a dependency-health breaker. Use a rolling window, minimum sample count and carefully selected failure signals.

[Azure Circuit Breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker).

## 5. Bulkheads, rate limits and concurrency

A bulkhead isolates resource pools so one failing or expensive dependency cannot consume all capacity.

Example:
- Model provider: 20 concurrent calls.
- Retrieval: 40 concurrent calls.
- Lab-control tools: 2 concurrent calls.
- Per-tenant: separate request and token quotas.

A semaphore or bounded worker pool limits concurrency. A queue must also be bounded; otherwise overload simply moves into memory and increases latency.

Rate limiting controls request frequency (for example, token bucket). Concurrency limiting controls in-flight work. Both may be needed.

Enforce budgets per tool/dependency, workflow, tenant, model/provider and global service.

## 6. Graceful degradation

When a dependency is unavailable, preserve the safe subset of functionality.

| Dependency failure | Safe degradation |
|---|---|
| Vector search unavailable | Use approved exact-ID lookup or report retrieval unavailable |
| LLM provider outage | Return cached, clearly dated status or queue the task |
| Specialist unavailable | Use deterministic checklist or abstain |
| Telemetry backend unavailable | Buffer bounded, redacted events; never block safety checks |
| Lab control unavailable | Do not execute; preserve request for approved retry |
| Verifier unavailable | Do not claim verified completion |

A fallback must not silently change the meaning or assurance level. Label partial, stale or unverified output explicitly.

## 7. Agent-specific reliability hazards

1. Retrying a model call can change the answer. Record attempt and model version.
2. Tool side effects can be ambiguous. Reconcile using idempotency keys or operation status.
3. Multi-agent fan-out multiplies load. Bound workers, depth and total calls.
4. Planner loops consume budgets. Enforce step, token, wall-clock and tool-call ceilings outside the model.
5. Fallback can weaken safety. Preserve authorization and verification gates on every route.
6. Cancellation must reach children. A timed-out parent must not leave hidden work running.

## 8. Hands-on lab: deterministic fault-injection runtime

Run:

~~~bash
cd daily-lessons/day-035
python lab.py
~~~

The standard-library lab models:
- Retry classification and capped exponential full jitter (seeded for reproducibility).
- A shared retry budget.
- End-to-end deadline checks.
- A circuit breaker with closed/open/half-open states.
- Bulkhead concurrency admission.
- Deterministic fake dependency failures.
- Graceful fallback and hard failure for unsafe operations.

The simulator uses injected time and deterministic outcomes so tests do not sleep or depend on network availability. It is a teaching model, not a production distributed circuit breaker: production state may need to be shared across processes, and real cancellation must reach the underlying client.

### Exercises
1. Make 429 responses honor a supplied Retry-After value.
2. Add a per-tenant token bucket.
3. Simulate a lost response after a side effect and reconcile by idempotency key.
4. Add half-open probe concurrency of one.
5. Compare fixed backoff, exponential backoff and jitter under synchronized clients.
6. Add a bounded queue and reject-on-overload behavior.
7. Add cancellation propagation to child tool calls.
8. Measure cost and p95 latency per successful task.

## 9. Production architecture — A41: Agent Resilience and Dependency Protection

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

### Seven reusable agent patterns

| Pattern | Reliability application |
|---|---|
| Deterministic workflow | Deadlines, state transitions, retry and fallback policy |
| Single agent + typed tools | Bounded tool loop and per-tool resilience |
| Router-specialist | Route around unhealthy specialists without bypassing policy |
| Planner-executor-verifier | Budget each phase; verify partial results |
| Supervisor-worker | Bound fan-out and isolate worker pools |
| Event-driven | Backoff, visibility timeout, DLQ and idempotent consumers |
| Human-in-the-loop | Persist approval waits; never auto-repeat consequential actions |

### Component boundaries
- Deadline/budget controller owns workflow limits.
- Retry coordinator owns retry classification and aggregate budgets.
- Circuit breaker owns dependency health state.
- Bulkhead/rate limiter owns capacity admission.
- Tool adapter owns protocol-specific error mapping and idempotency.
- Fallback policy owns safe reduced functionality.
- Verifier owns claims about completion.
- Telemetry owns redacted reliability events.

### State and memory
Persist workflow deadline, step ID, attempts, idempotency key, dependency classification, breaker policy version, partial results and next eligible retry time. Do not store transient breaker state in conversational memory. Distributed breakers require an explicit choice between local isolation and shared coordination; shared state improves consistency but adds a dependency and contention.

### Security and safety
Retries never bypass authorization. Revalidate permissions when resuming a durable workflow. Do not automatically retry resets, writes, firmware updates or other consequential actions without receiver-side idempotency and policy approval. Label stale or partial fallback results.

### Evaluation and observability
Fault-inject timeouts, 429/503, connection resets, permanent 4xx, provider outages, slow tools, queue saturation, cancellation and ambiguous side effects. Measure success within deadline, retry amplification, breaker transitions, bulkhead rejection, queue age, fallback rate, cancellation completion, p50/p95 latency and cost per verified success.

### Cost and latency trade-offs
Retries improve completion probability only when faults are transient and budget remains. They also consume tokens, money and time. Circuit breakers reduce wasted calls but can reject work during recovery. Bulkheads preserve critical capacity but may lower peak utilization. Tune policies using workload tests and SLOs.

**Release principle:** every workflow has a deadline and resource budget; every retry is classified and bounded; every side effect is idempotent or reconciled; every fallback preserves safety and labels reduced assurance.

## Five review questions

1. Why is a timeout not proof that a remote tool did not execute?
2. How does a shared retry budget prevent retry storms beyond per-request limits?
3. What is the difference between retry and circuit breaker?
4. Why do bulkheads need bounded queues as well as concurrency limits?
5. What must remain unchanged when an agent uses a degraded fallback?

## Key terminology

| Term | Meaning |
|---|---|
| Deadline | Absolute end time for a whole task |
| Timeout | Maximum duration of one operation |
| Backoff | Increasing delay between retries |
| Jitter | Randomized delay to desynchronize callers |
| Retry budget | Aggregate allowance for retries |
| Circuit breaker | Fail-fast protection for unhealthy dependencies |
| Bulkhead | Isolation of capacity/resource pools |
| Rate limiter | Controls request frequency |
| Graceful degradation | Safe reduced functionality |
| Retry amplification | Multiplication of attempts across layers |
| DLQ | Dead-letter queue for exhausted/poison work |
| Reconciliation | Discovering whether an ambiguous side effect occurred |

## References

1. [Microsoft Azure — Transient fault handling](https://learn.microsoft.com/en-us/azure/architecture/best-practices/transient-faults)
2. [Microsoft Azure — Circuit Breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)
3. [Microsoft Azure — Retry pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/retry)
4. [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
5. [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/)
6. [AWS Builders' Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

## Five-minute takeaway

A resilient agent is not one that never fails. It detects failures correctly, stops unsafe work, retries only when safe, protects dependencies, returns truthful partial results or abstains, recovers without duplicating side effects, and leaves telemetry explaining what happened.
