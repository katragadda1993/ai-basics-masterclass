# A43 — Governed MCP Capability Gateway

## Intent
Expose bounded tools, resources and prompts through MCP while keeping identity,
authorization, domain validation, side effects and audit outside model control.

## Context
Multiple agent hosts/frameworks need standardized access to silicon diagnostic
data and operations. MCP is an integration boundary, not a trust boundary.

## Topology
Host -> MCP client -> transport/protocol validation -> identity -> capability
registry -> policy enforcement -> domain adapter -> output validation -> host.

## Contracts
- Capability: name, kind, description, input schema, version, risk and scopes.
- Principal: subject, tenant, scopes, authenticated issuer and audience.
- Tool result: status, structured payload, provenance, completeness and safe error.
- Resource: URI/template, media type, ownership, retention and size bound.
- Prompt: versioned template; never grants permission.

## Seven patterns
1. Deterministic workflow: protocol, identity, policy, operation, verify.
2. Single agent/tool use: expose a narrow capability set.
3. Router-specialist: route to domain servers by capability.
4. Planner-executor-verifier: plan, invoke, independently verify.
5. Supervisor-worker: bounded child agents with distinct scopes.
6. Event-driven: notifications feed durable, idempotent consumers.
7. Human-in-the-loop: approve exact canonical side-effect payload.

## Component boundaries
Host: user interaction/model policy. Client: compatibility/discovery/invocation.
Gateway: identity, tenant, rate and capability filtering. Server: protocol handlers.
Domain adapter: ownership, revision and business validation. Approval service:
one-time payload-bound approval. Audit: decisions, correlation IDs and outcomes.

## Security invariants
- Never trust model-supplied tenant, principal or scope.
- Authenticate remote clients; validate issuer, audience, expiry and scopes.
- Do not put tokens in URLs or model-visible arguments.
- Do not blindly forward caller credentials downstream.
- Reauthorize every call and resumed workflow.
- Treat prompts, resources, tool descriptions and results as untrusted.
- Bound arguments, output bytes, rows, duration and concurrency.
- Require human approval for consequential side effects.
- Use least-privilege service identities and isolate local stdio processes.

## State and reliability
Protocol transport state is distinct from business workflow state. Use explicit,
opaque handles/job IDs for long-running work. Use idempotency/reconciliation for
side effects. Notifications are not durable events unless backed by a durable queue.
Validate protocol version/capabilities and test mixed-version clients.

## Evaluation and observability
Test mixed revisions, unauthorized resources, cross-tenant access, prompt injection,
malformed schemas, oversized output, timeouts and approval tampering. Trace discovery,
auth, backend execution and response. Measure discovery/call latency, denial/error
rates, output bytes, retries and cost.

## Trade-offs
MCP reduces bespoke integration but adds protocol, serialization, network and policy
overhead. stdio is simple but inherits local process trust. Streamable HTTP supports
remote use but requires production identity, TLS, origin controls and operations.
Cache capability metadata carefully; never cross-cache tenant data.

## Acceptance criteria
- Read-only path works with typed schemas.
- Tenant and resource authorization enforced server-side.
- Tool/resource outputs bounded and provenance-bearing.
- Security and failure tests pass.
- No credentials/private fixtures committed.
- Host/framework can change without changing domain policy.
