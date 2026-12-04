# A39 — Secure Agent Tool Gateway and Policy Enforcement

## Purpose
A reusable boundary that lets an LLM propose tool calls while deterministic services authenticate, authorize, validate, constrain and audit every external effect.

## Non-goals
- A prompt that claims to prevent all injection.
- A model-generated role or permission system.
- A generic shell or unrestricted HTTP proxy.
- A replacement for OAuth, IAM, sandboxing or application security review.

## Request contract
```yaml
principal:
  subject: authenticated-actor
  tenant: derived-from-verified-identity
  scopes: server-issued
invocation:
  tool_id: read_trace
  schema_version: 1
  resource_ref: trace-1042
  arguments: {}
  correlation_id: workflow-033
  idempotency_key: workflow-033:step-4:v1
policy_context:
  environment: lab
  purpose: diagnostic-investigation
  risk_class: read_only
```

Never accept principal, tenant, scopes or approval status as authoritative model arguments.

## Architecture
```mermaid
flowchart TD
 U[User / event] --> ID[Identity gateway]
 ID --> A[Agent / planner]
 A --> TC[Typed tool proposal]
 TC --> V[Schema and semantic validation]
 V --> P[Policy decision point]
 P -->|Deny| D[Audited denial]
 P -->|Allow read| R[Read-only adapter]
 P -->|Approval required| H[Human approval service]
 H --> P2[Revalidate exact payload]
 P2 --> X[Scoped execution adapter]
 R --> O[Output validation / redaction]
 X --> O
 O --> A
 P --> L[Immutable audit trail]
 O --> L
```

## Component boundaries
- **Identity gateway:** validates credentials and creates a trusted principal context.
- **Agent runtime:** proposes an action; cannot mint scopes or change identity.
- **Tool registry:** versioned schemas, risk class, timeout, output cap and required scope.
- **Policy decision point (PDP):** evaluates principal + action + resource + environment + approval.
- **Policy enforcement point (PEP):** blocks execution unless a current allow decision exists.
- **Tool adapter:** uses short-lived, narrowly scoped credentials.
- **Output guard:** validates schema/size, redacts secrets and labels provenance.
- **Audit service:** records decision, policy version, resource, correlation and effect receipt without secret payloads.
- **Approval service:** issues expiring, one-time approvals bound to canonical action payload hashes.

## Seven architecture patterns
| Pattern | Application |
|---|---|
| Deterministic workflow | Mandatory policy and risk gates before execution |
| Single agent + typed tools | Small allowlist and bounded tool loop |
| Router-specialist | Specialists separated by domain and permission scope |
| Planner-executor-verifier | Plan is a proposal; execution is gated; effects are independently checked |
| Supervisor-worker | Each worker receives only its required tools/data |
| Event-driven | Authenticate event producer; reauthorize at consumption; deduplicate |
| Human-in-the-loop | Approve exact high-impact action payload and expiry |

## Security invariants
1. Deny by default; fail closed when policy cannot be evaluated.
2. Derive subject and tenant from verified identity, never from model output.
3. Authorize every resource access, not only tool names.
4. Treat user input, memory, retrieved documents and tool output as untrusted.
5. Do not pass arbitrary model strings to shell, SQL, code interpreters or unrestricted URL fetchers.
6. Validate both tool arguments and tool results.
7. Use short-lived audience-bound credentials; do not forward tokens to unrelated services.
8. Bind approval to principal, tool, canonical arguments, resource, environment, policy version, expiry and one-time nonce.
9. Enforce time, rate, output-size, token and spend limits.
10. Keep secrets out of prompts, memory and logs; use redaction and secret managers.
11. Sandbox code execution with non-root identity, restricted filesystem/network and resource quotas.
12. Reauthorize on retries and after workflow resume; do not treat a stale approval as a standing permission.

## State and reliability
Keep identity, workflow state, conversation memory, tool credentials and audit records separate. Use idempotency keys for side effects, replay protection for approvals, bounded retries, timeouts, cancellation and durable execution receipts. If a policy dependency is unavailable, fail closed for high-impact operations.

## Evaluation and observability
Test direct/indirect prompt injection, cross-tenant access, scope escalation, confused-deputy attempts, malformed arguments, oversized output, replay, stale approval, policy outage, secret leakage and tool-server compromise. Track allow/deny reasons, policy latency, approval wait, injection-test success, tool failures, p50/p95 latency and cost per authorized task. Redact sensitive values.

## Rollout gates
- Threat model and data-flow review completed.
- All tools have schemas, scopes, risk classifications and owners.
- Negative authorization tests pass.
- High-impact operations require payload-bound approval.
- Output validation and audit redaction tests pass.
- Sandboxing and egress controls verified where code/network tools exist.
- Independent security review and human production approval recorded.

## Trade-offs
A gateway adds latency and operational complexity, but centralizes enforcement and makes security testable. Fine-grained scopes reduce blast radius but increase policy management. Human approval reduces autonomy and throughput but is appropriate for irreversible or high-impact actions. Prompt classifiers can add defense-in-depth but must never replace authorization.
