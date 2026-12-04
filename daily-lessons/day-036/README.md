# Session 036 — Agent Frameworks and Orchestration: LangGraph, CrewAI, Google ADK and Microsoft Agent Framework

**Phase 6 · LLM application and agent engineering · 60 minutes**

## Continuity and purpose
Session 035 built reliability primitives. This session examines how frameworks compose agents, tools, state and control flow. The objective is framework literacy and portability, not choosing a fashionable library.

## Learning objectives
1. Distinguish model SDK, agent framework, workflow engine and deployment runtime.
2. Compare graph/state-machine, role/task, workflow-plus-team and event-driven orchestration.
3. Explain typed contracts, state ownership, checkpointing and interrupts.
4. Select a framework from requirements and operational constraints.
5. Build a framework-independent orchestrator.
6. Preserve security, reliability, evaluation and observability boundaries.

## 60-minute plan
| Time | Topic |
|---|---|
| 0–7 | Frameworks versus architecture |
| 7–18 | Orchestration models |
| 18–31 | Framework comparison |
| 31–39 | State, tools, interrupts and portability |
| 39–52 | Python lab |
| 52–57 | Production architecture |
| 57–60 | Review |

## 1. What does an agent framework provide?
A model API sends prompts and receives model outputs. An agent framework may add agent/tool abstractions, message contracts, loops, graphs, handoffs, state, checkpoints, interrupts, streaming, tracing and evaluation integrations.

A workflow engine provides durable execution semantics. A framework may integrate one, but an in-process graph is not automatically a durable workflow. A model SDK is not a policy engine. A framework's tool abstraction does not replace authorization.

**Architecture first, framework second.** Define workflow, trust boundaries, state contracts and failure behavior before choosing libraries.

## 2. Four orchestration models

### Graph/state-machine
Nodes implement bounded steps; edges encode transitions and conditions.

~~~text
INTAKE -> ROUTE -> RETRIEVE -> ANALYZE -> VERIFY
                    |             |
                    +----> REVIEW-+
VERIFY -> COMPLETE / ABSTAIN
~~~

Good for explicit branches, loops, inspectable state, checkpoints and human interrupts. Trade-off: graph design and state migrations require discipline. A graph does not make external side effects exactly-once.

### Role/task or crew orchestration
Tasks are delegated to agents with different roles/capabilities. Useful for research, synthesis and bounded specialist collaboration. Risks: hidden handoffs, duplicated context, unclear ownership and extra model calls. Start with one agent; add roles only when specialization measurably improves outcomes.

### Workflow plus autonomous team
A deterministic flow owns business state and invokes a crew for bounded reasoning. The flow validates inputs/outputs, controls retries, deadlines and approval. This is often a useful production compromise: deterministic outer control, model-driven inner work.

### Event-driven actor/message orchestration
Independent agents/services communicate through typed messages and events. Useful for distributed asynchronous workloads. Trade-offs: eventual consistency, duplicate delivery, schema evolution and distributed tracing. Use inbox/outbox, idempotency, correlation IDs and bounded queues.

## 3. Framework landscape — verify versions before adoption

| Framework | Mental model | Strong fit | Trade-off |
|---|---|---|---|
| **LangGraph** | Explicit graph with state, nodes and edges | Stateful branching, interrupts, checkpointing | Graph/state design and persistence operations need care |
| **CrewAI** | Flows coordinate Crews of role-oriented agents | Task/role delegation inside controlled flow | Autonomy can increase token use and handoff variability |
| **Google ADK** | Agents, tools and deterministic workflow agents | Composable agents and sequential/parallel/loop workflows | Verify model, tool and deployment compatibility |
| **Microsoft Agent Framework** | Agent abstractions plus workflow orchestration | Microsoft ecosystem and typed multi-agent workflows | Assess maturity, integrations and migration path |
| **AutoGen** | Historical message-driven framework | Learning older patterns and reading existing systems | Repository is archived; not a new production default |

LangGraph persistence distinguishes thread-scoped checkpoints from longer-lived stores; interrupts can suspend and resume graph execution. CrewAI documents a Flow-first approach, with Crews invoked for collaboration. ADK distinguishes LLM agents from deterministic workflow agents. Microsoft's AutoGen repository is archived and directs new users to Microsoft Agent Framework.

Official references:
- LangGraph: https://docs.langchain.com/oss/python/langgraph/overview
- Persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- Interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
- CrewAI: https://docs.crewai.com/
- CrewAI production architecture: https://docs.crewai.com/en/concepts/production-architecture
- Google ADK: https://google.github.io/adk-docs/
- Microsoft Agent Framework: https://learn.microsoft.com/en-us/agent-framework/overview/
- AutoGen archive notice: https://github.com/microsoft/autogen

Do not compare marketing claims or toy demos. Pin versions and benchmark the same tasks, model, tools, budgets and evaluation set.

## 4. Worked example: SoundWire diagnostic workflow
Task: investigate a capture where CLOCK_VALID and PORT_READY are low.
1. Deterministic intake validates board, revision and trace identity.
2. Router selects the SoundWire specialist.
3. Specialist proposes read-only evidence queries using typed tools.
4. Tool gateway enforces identity, tenant scope and permissions.
5. Verifier checks revision, register definitions and evidence references.
6. Insufficient evidence routes to clarification/review.
7. Report separates observation, hypothesis and next experiment.

No framework may turn an unverified hypothesis into a confirmed root cause. A checkpoint does not guarantee exactly-once hardware operations; tool adapters still need idempotency/reconciliation and policy enforcement.

## 5. State, memory and typed contracts

| Data | Owner |
|---|---|
| Current run state | Orchestrator/checkpointer |
| Long-term facts/preferences | Governed memory store |
| Tool permissions | Identity and policy service |
| External side-effect receipt | Tool adapter/target service |
| Trace and metrics | Observability backend |
| Model KV cache | Inference runtime |

Use versioned typed messages, not arbitrary dictionaries. Include run ID, correlation ID, schema version, tenant scope, deadline, payload and provenance. Validate input and output.

Framework-neutral ports:

~~~python
class Specialist:
    def run(self, task: Task, tools: ToolPort) -> Proposal:
        ...

class Verifier:
    def verify(self, proposal: Proposal, evidence: list[Evidence]) -> Verdict:
        ...
~~~

The framework adapter translates native messages/state to application contracts. Business rules, authorization and evaluation remain outside the framework.

## 6. Practical Python lab

Run:

~~~bash
cd daily-lessons/day-036
python lab.py
~~~

Python 3.10+, standard library only. The lab implements typed task/proposal/evidence/verdict contracts, deterministic orchestration, router-specialist selection, planner-executor-verifier sequencing, approval-required handling, a framework adapter interface and tests for unknown route, missing evidence, revision mismatch and high-impact action.

Fake tools never access a real device or external service. This is a reference exercise, not a production framework benchmark.

Exercises:
1. Add a second specialist and route by explicit capability.
2. Reject evidence whose device revision differs from the task.
3. Add a checkpoint and resume from the last completed deterministic step.
4. Simulate duplicate delivery with an idempotency key.
5. Add deadline and model/tool-call budgets.
6. Implement a second adapter without changing workflow policy.
7. Compare one-agent and specialist routing on a golden dataset.

## 7. Production architecture — A42: Framework-Neutral Agent Orchestration Boundary

~~~mermaid
flowchart TD
 A[API / Event] --> B[Identity + typed intake]
 B --> C[Durable workflow controller]
 C --> D[Framework adapter]
 D --> E[Agent / graph / crew / actor runtime]
 E --> F[Typed application ports]
 F --> G[Policy + tool gateway]
 G --> H[External tools and data]
 H --> I[Evidence normalizer]
 I --> E
 E --> J[Independent verifier]
 J --> K{Decision}
 K -->|Pass| L[Result]
 K -->|Unknown / high risk| M[Human approval]
 M --> C
 K -->|Fail| N[Bounded repair / abstain]
 C --> O[Checkpoint + event log]
 E --> P[Trace / metrics / evaluation]
 G --> P
~~~

### Seven reusable patterns
| Pattern | Framework mapping |
|---|---|
| Deterministic workflow | Graph nodes, Flow steps or explicit state machine |
| Single agent + tools | One bounded agent behind typed ports |
| Router-specialist | Conditional edge, capability router or manager delegation |
| Planner-executor-verifier | Three typed stages and independent verifier |
| Supervisor-worker | Manager/crew or parent workflow with bounded children |
| Event-driven | Typed messages, event triggers and idempotent consumers |
| Human-in-the-loop | Durable interrupt/approval state and payload-bound resume |

### Component boundaries and operations
- Domain layer: task contracts, invariants and business rules; no framework imports.
- Orchestration adapter: maps framework state/messages to domain ports.
- Agent runtime: model reasoning and routing.
- Tool gateway: authentication, authorization, schema validation and idempotency.
- Durability layer: checkpoints, event log and external receipts.
- Verifier: independent evidence and outcome checks.
- Operations: tracing, evaluation, release gates and budgets.

State/memory: separate workflow checkpoints, transcripts, long-term memory, evidence artifacts, tool receipts and model KV cache. Version schemas and define migration/replay before framework upgrades.

Security: framework prompts and role names are not authorization. Enforce tenant/resource checks at the tool gateway. Treat agent messages and retrieved content as untrusted.

Reliability: bound loops, fan-out, queue depth, retries, tokens and wall-clock time. Persist before approval waits. Resume with reauthorization. External side effects require idempotency or reconciliation.

Evaluation: compare frameworks on the same golden cases. Measure task success, tool correctness, evidence coverage, policy violations, recovery, p95 latency, tokens and cost per verified task. Include fault injection and upgrade regression tests.

Observability: propagate run/trace/correlation IDs across model, agent, tool, queue and human approval spans. Redact prompts/secrets; avoid high-cardinality metric labels.

**Selection rule:** choose the simplest framework meeting durability, control-flow, deployment, security and operability requirements. Keep domain contracts portable.

## Five review questions
1. How does graph/state-machine orchestration differ from role/task orchestration?
2. Why can a deterministic outer workflow with a bounded crew be safer than unconstrained multi-agent chat?
3. What must remain outside the framework for portability and security?
4. Why does a checkpoint not guarantee exactly-once external side effects?
5. Which measurements make a framework comparison fair?

## Key terminology
| Term | Meaning |
|---|---|
| Orchestration | Control of agents, tools and execution order |
| Graph | Nodes and transitions representing a workflow |
| Checkpointer | Persists execution state for resume |
| Interrupt | Durable pause awaiting external input |
| Crew | Coordinated role-oriented agent group |
| Actor/runtime | Message-driven independent execution unit |
| Adapter | Translates framework APIs to stable application contracts |
| Port | Framework-independent capability interface |
| Schema evolution | Safe change to persisted/message contracts |
| Workflow determinism | Explicit control of transitions and side effects |

## References
1. LangGraph overview/persistence: https://docs.langchain.com/oss/python/langgraph/overview and https://docs.langchain.com/oss/python/langgraph/persistence
2. LangGraph interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
3. CrewAI production architecture: https://docs.crewai.com/en/concepts/production-architecture
4. Google ADK: https://google.github.io/adk-docs/
5. Microsoft Agent Framework: https://learn.microsoft.com/en-us/agent-framework/overview/
6. AutoGen archive and migration direction: https://github.com/microsoft/autogen
7. OpenTelemetry GenAI conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/

## Five-minute takeaway
Frameworks accelerate implementation; they do not remove architecture responsibilities. Keep domain contracts, authorization, durable side-effect handling, verification and evaluation independent. Choose orchestration by workflow requirements, not by the number of agents in a demo.
