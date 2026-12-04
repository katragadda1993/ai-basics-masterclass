# A42 — Framework-Neutral Agent Orchestration Boundary

## Purpose
Use LangGraph, CrewAI, Google ADK, Microsoft Agent Framework or a custom runtime without embedding domain policy and tool authority inside framework-specific code.

## Design
- Domain contracts define Task, Evidence, Proposal, Verdict and typed capability ports.
- Orchestration adapter translates framework-native state/messages into domain contracts.
- Durable workflow controller owns run state, deadlines, checkpoints and resume.
- Agent runtime performs bounded model reasoning and routing.
- Tool gateway enforces identity, tenant/resource authorization, schema validation and idempotency.
- Independent verifier checks evidence and terminal claims.
- Human approval is durable and bound to the exact canonical action payload.
- Observability propagates trace/run/correlation IDs across model, tool, queue and approval spans.

## Pattern mappings
| Pattern | Implementation |
|---|---|
| Deterministic workflow | Explicit graph/state machine or flow |
| Single agent + tools | One bounded agent behind typed ports |
| Router-specialist | Capability router and conditional transition |
| Planner-executor-verifier | Separate typed stages and independent verifier |
| Supervisor-worker | Parent run with bounded child tasks |
| Event-driven | Typed messages, inbox/outbox and idempotent consumers |
| Human-in-the-loop | Persisted interrupt and payload-bound approval |

## Framework selection
- LangGraph: explicit state graphs, checkpointing and interrupts.
- CrewAI: Flow-first control with bounded Crews for collaboration.
- Google ADK: composable LLM agents and deterministic sequential/parallel/loop workflow agents.
- Microsoft Agent Framework: current Microsoft direction for agent and workflow development.
- AutoGen: historical reference; repository is archived. Prefer successor direction for new Microsoft-aligned projects.

Confirm release, language support, persistence backend, license, security posture and deployment compatibility before adoption.

## Non-negotiable boundaries
1. Framework role names and prompts are not authorization.
2. Domain rules and resource permissions live outside the LLM/framework.
3. Persisted state is schema-versioned and migratable.
4. External side effects require idempotency or reconciliation.
5. Tool input/output are typed and validated.
6. Checkpoint/replay never blindly repeats side effects.
7. Approval is tied to exact payload, target, policy version and expiry.
8. Verification is independent of the generator.

## State and memory
Separate workflow checkpoint, conversation transcript, long-term memory, evidence artifacts, external tool receipts and model KV cache. Persist only required state. Define retention and deletion.

## Reliability and resource governance
Set maximum graph steps, agent handoffs, worker fan-out, tool calls, tokens, wall-clock deadline, queue depth and retry budget. Use cancellation propagation, bounded queues, circuit breakers and safe fallback. Resume must reauthorize.

## Evaluation
Run the same versioned golden dataset across candidate frameworks. Measure task success, tool correctness, evidence coverage, policy violations, resume correctness, duplicate side effects, p50/p95 latency, token use and cost per verified task. Include fault injection and upgrade regression tests.

## Security
Tenant/resource authorization occurs at the tool gateway. Treat agent messages and retrieved content as untrusted. Redact telemetry. Pin dependencies and framework versions. Review supply chain and maintenance status.

## References
- https://docs.langchain.com/oss/python/langgraph/overview
- https://docs.crewai.com/
- https://google.github.io/adk-docs/
- https://learn.microsoft.com/en-us/agent-framework/overview/
- https://github.com/microsoft/autogen
