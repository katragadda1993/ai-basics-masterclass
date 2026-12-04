# Session 037 — MCP Engineering: Model Context Protocol Servers, Resources, Prompts, Tools and Production Integration

**Phase 6–7 · LLM application and agent engineering · 60 minutes**

## Continuity and purpose
Session 036 compared agent orchestration frameworks and established framework-neutral interfaces. This session adds a standard integration boundary between agent hosts and external systems.

**Core question:** How can agents discover and safely use engineering data and operations through a protocol independent of the model provider and orchestration framework?

We will design a read-only silicon-diagnostics MCP server first, then examine how to extend it safely.

## Learning objectives
1. Explain MCP hosts, clients, servers and JSON-RPC.
2. Distinguish tools, resources and prompts.
3. Understand protocol versioning and the 2026 stateless HTTP direction.
4. Compare stdio and Streamable HTTP.
5. Design typed, bounded tool contracts.
6. Secure remote and local MCP servers.
7. Handle errors, pagination, notifications and long-running work.
8. Build and test a small diagnostic MCP server.
9. Integrate MCP behind framework-neutral ports.
10. Evaluate security, reliability, latency and cost.

## 60-minute plan
| Time | Topic |
|---|---|
| 0–6 | MCP motivation and architecture |
| 6–15 | Protocol lifecycle and JSON-RPC |
| 15–24 | Tools, resources and prompts |
| 24–33 | Transports, auth and security |
| 33–47 | Build and inspect a diagnostic server |
| 47–55 | Production architecture |
| 55–60 | Review |

## 1. What MCP solves
Without a shared integration protocol, every agent framework and tool provider can invent its own discovery, schema, invocation and result format. MCP standardizes how an AI application obtains context and invokes capabilities.

MCP does **not** standardize model reasoning, guarantee that a tool is safe, or replace business authorization.

- **Host:** AI application owning user interaction, policy and model orchestration.
- **Client:** protocol component inside the host that connects to a server.
- **Server:** exposes tools, resources and prompts.
- **Transport:** carries protocol messages.
- **Backend:** performs the actual domain operation.

One host may connect to multiple servers; one server may expose capabilities backed by databases, APIs, files or domain services.

## 2. Protocol and lifecycle
MCP uses JSON-RPC 2.0 request/response and notification patterns. Version and capability compatibility matter; optional capabilities must not be assumed.

A session-oriented lifecycle in earlier revisions is conceptually:

~~~text
Client                         Server
  | ---- initialize ----------> |
  | <--- capabilities/version - |
  | ---- initialized ---------->|
  | ---- tools/list -----------> |
  | <--- tool definitions ------ |
  | ---- tools/call -----------> |
  | <--- structured result ---- |
~~~

**Version note:** The 2026-07-28 specification makes the protocol core stateless and removes the old HTTP session handshake/session-ID model; requests carry protocol metadata. Earlier 2025-11-25 implementations use initialize/initialized. Do not mix assumptions across revisions. Pin a protocol/SDK compatibility target and test clients and servers together.

The base protocol covers versioning, JSON-RPC message patterns and capabilities. Implement optional capabilities only when needed and advertise them explicitly.

## 3. Tools, resources and prompts

| Primitive | Purpose | Diagnostic example |
|---|---|---|
| Tool | Callable bounded operation | Read a register snapshot |
| Resource | Addressable context/data | Capture metadata URI |
| Prompt | Reusable interaction template | SoundWire triage checklist |

### Tools
Tools are model-discoverable and callable. Each has a name, description and input schema. Good tools include `list_device_revisions`, `read_register_snapshot`, `get_trace_metadata`, `search_kernel_symbols`.

Avoid generic `run_shell`, `read_any_file` and `write_register`. Narrow tools reduce blast radius and make policy testable.

A schema validates shape and types, not authorization or domain truth. The backend must re-check ownership, revision, range, state and permission.

### Resources
Resources are identified by URIs and expose data/context for reading. Resource templates allow parameterized URIs. Access control, tenant scope, size limits and redaction still apply.

Example: `silicon://devices/device-17/traces/cap-77/metadata`

Never put secrets or bearer tokens in resource URIs.

### Prompts
Prompts are reusable templates that a host can present or use to guide a workflow. They are not privileged policy. A prompt named `triage_soundwire` cannot grant access to a device or override server authorization.

## 4. Transport choices

| Transport | Typical use | Trade-off |
|---|---|---|
| stdio | Local process spawned by host | Simple; process/environment trust and stdout discipline matter |
| Streamable HTTP | Remote/shared server | TLS, auth, origin protection, quotas and operations required |
| Legacy HTTP+SSE | Older-client compatibility | Legacy path; avoid for new deployments unless required |

For stdio, stdout is the protocol channel: diagnostics belong on stderr or a logger. A compromised local server can inherit host environment/filesystem access if launched with excessive privileges.

For remote deployments, use TLS, authenticate clients, validate origins/hosts, enforce per-tenant authorization and rate limits. Network reachability does not imply trust.

## 5. Worked example: read-only silicon diagnostics
User asks: "Why was SoundWire port readiness low in capture cap-77?"

Expose:
1. Resource: `silicon://captures/cap-77/metadata`
2. Tool: `get_capture_registers(capture_id, register_names)`
3. Tool: `get_device_revision(device_id)`
4. Prompt: `soundwire_capture_triage`

Return observed values, capture timestamp, device revision and evidence identifiers. The agent may form hypotheses, but the server must not declare "codec damaged" from a status bit.

A result distinguishes:
- Observation: directly read value.
- Interpretation: derived using a versioned register specification.
- Unknown: required evidence missing or revision ambiguous.

## 6. Typed tool design
A good tool contract is narrow, task-oriented, explicit, bounded, versioned and clear about side effects.

Example input:

~~~json
{
  "capture_id": "cap-77",
  "register_names": ["CLOCK_VALID", "PORT_READY"]
}
~~~

Semantic validation must check:
- Does the authenticated principal have access to the capture?
- Does the capture belong to the resolved device?
- Are registers supported by this device revision?
- Is the result within size/time limits?
- Is the operation read-only?

Never trust tenant IDs or permissions supplied by the model. Resolve identity from authenticated context.

## 7. Errors, notifications and long-running work
Use actionable error categories:
- Invalid arguments: do not retry unchanged.
- Not found: avoid leaking existence to unauthorized callers.
- Permission denied: fail closed.
- Rate limited: provide retry guidance where supported.
- Dependency unavailable: bounded retry at the appropriate layer.
- Partial evidence: explicit completeness metadata.

Notifications report events without expecting a response. Resource-update notifications may help hosts refresh context when supported. Notifications are not durable event delivery unless a separate reliable event system provides that guarantee.

Long-running operations need explicit task/job IDs, status, cancellation and durable state at the application layer. Do not assume a protocol request is a durable workflow. Use a workflow engine/queue when work must survive process restarts.

Paginate large lists and cap result sizes. Do not dump an entire trace or repository into one tool response.

## 8. Security model
MCP expands the tool surface; Session 033's security boundaries remain mandatory.

**Threats:** malicious/compromised server, tool-description poisoning, indirect prompt injection in resource content, confused-deputy access through server credentials, cross-tenant access, token leakage, oversized output and dangerous tool invocation.

**Controls**
1. Connect only to trusted, reviewed servers.
2. Authenticate remote clients; validate issuer, audience, expiry and scopes.
3. Keep tokens in authorization headers/fields, never URLs or model-visible arguments.
4. Do not blindly forward caller tokens downstream.
5. Enforce authorization at the backend for every resource/tool call.
6. Use least-privilege service identities and per-tool allowlists.
7. Require human approval for consequential side effects.
8. Treat tool descriptions, prompts, resources and outputs as untrusted data.
9. Validate output schemas, redact secrets and cap bytes/rows/time.
10. Pin dependencies, review server provenance and log security decisions.

The protocol does not make a server safe merely because it speaks MCP.

## 9. Practical lab: read-only diagnostic MCP server

Repository artifacts:
- `server.py`: SDK-based example server.
- `lab.py`: dependency-free contract and policy tests.
- `requirements.txt`: pinned SDK baseline.

Run contract tests:

~~~bash
cd daily-lessons/day-037
python lab.py
~~~

Python 3.11+ for the SDK server. Install the pinned dependency in requirements, then run `python server.py` and connect an MCP Inspector/client over stdio. The example uses synthetic fixtures; it never accesses real hardware.

The example demonstrates typed tool registration, a read-only resource, reusable prompt, principal-to-capture authorization, revision validation, bounded results and denial of write-like operations.

**SDK compatibility note:** The example pins the Python SDK 1.30.0 API as a reproducible teaching baseline. The official Python SDK has a newer v2 line; verify its migration guide before using this example as a new production dependency. Do not silently combine SDK v1 code with v2 protocol assumptions.

### Exercises
1. Add a resource template for trace metadata.
2. Add a second tenant and test cross-tenant denial.
3. Add an unsupported-register error.
4. Add output-size and deadline limits.
5. Design authenticated Streamable HTTP deployment.
6. Add a mutation tool only behind payload-bound approval; never connect it to real hardware.
7. Connect a framework-neutral client adapter and test discovery/calls.

## 10. Production architecture — A43: Governed MCP Capability Gateway

~~~mermaid
flowchart TD
 A[Agent host / framework] --> B[MCP client adapter]
 B --> C[Transport + protocol validation]
 C --> D[Identity and tenant resolution]
 D --> E[Capability registry]
 E --> F[Typed tool/resource/prompt router]
 F --> G[Policy enforcement point]
 G -->|Read allowed| H[Read-only domain adapter]
 G -->|Approval required| I[Human approval service]
 I --> J[Revalidate exact action]
 J --> K[Scoped side-effect adapter]
 H --> L[Output schema + redaction]
 K --> L
 L --> M[Host receives bounded result]
 G --> N[Audit and telemetry]
 L --> N
~~~

### Seven reusable patterns

| Pattern | MCP application |
|---|---|
| Deterministic workflow | Validate protocol, identity, policy, execute and verify |
| Single agent + tools | One agent discovers a narrow tool set |
| Router-specialist | Route to domain-specific MCP servers |
| Planner-executor-verifier | Plan sequence, execute, independently verify |
| Supervisor-worker | Coordinate bounded workers with separate scopes |
| Event-driven | Feed notifications into durable, idempotent consumers |
| Human-in-the-loop | Approve exact high-impact action payloads |

### Component boundaries
- Host: user interaction, model policy and orchestration.
- MCP client: discovery, transport and protocol compatibility.
- Gateway: identity, tenant and rate policy.
- Server: protocol handlers and capability registry.
- Domain adapter: business validation and backend calls.
- Approval service: payload-bound approval.
- Audit/telemetry: trace, decision and latency records.

### State, reliability, security
Keep protocol request state, business workflow state, conversation memory, resource data and external operation receipts separate. Stateless transport does not mean stateless business workflows. Use explicit opaque handles or durable workflow IDs for long-running work.

Bound request size, tool duration, concurrency and result bytes. Use idempotency/reconciliation for side effects. Reauthorize on every call and workflow resume. Notifications are not durable events unless backed by a durable queue.

Test mixed protocol revisions, unauthorized resources, cross-tenant access, prompt injection, malformed arguments, oversized output, timeouts and approval tampering. Trace discovery, authorization, backend operation and response.

### Cost and latency
MCP reduces bespoke integration but adds discovery, serialization, network and policy hops. Cache capability metadata only within a safe version/authorization scope. Never cache tenant-specific results across users. Keep tool descriptions concise and expose only relevant capabilities.

**Production rule:** MCP standardizes capability exchange; the host governs model use, the server enforces domain authorization, and the backend remains the final authority on data and side effects.

## 11. Five review questions
1. What is the difference between an MCP tool, resource and prompt?
2. Why is a valid input schema not sufficient authorization?
3. What changes when moving from stdio to Streamable HTTP?
4. Why does stateless transport not eliminate durable workflow state?
5. How should an agent handle malicious instructions embedded in a resource?

## 12. Key terminology
| Term | Meaning |
|---|---|
| Host | AI application containing MCP client |
| Client | Protocol participant connecting to server |
| Server | Exposes MCP capabilities |
| JSON-RPC | Request/response and notification message format |
| Tool | Callable operation |
| Resource | Addressable context/data |
| Prompt | Reusable interaction template |
| Capability negotiation | Agreement on supported protocol features |
| Stdio | Local process transport |
| Streamable HTTP | HTTP transport for remote MCP |
| Resource template | Parameterized resource URI |
| Elicitation | Server-requested user input, when supported |
| Idempotency | Safe repeat behavior for side effects |

## 13. Trustworthy references
1. [MCP specification overview — 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28)
2. [MCP tools — 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
3. [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk)
4. [Official TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk)
5. [OpenAI: Build an MCP server](https://developers.openai.com/plugins/build/mcp-server)
6. [OpenAI Agents SDK: MCP integration and security](https://openai.github.io/openai-agents-python/mcp/)
7. [MCP security best practices](https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices) — use guidance matching the deployed protocol revision.

## 14. Review checklist
- [ ] Explain host/client/server roles.
- [ ] Distinguish tools, resources and prompts.
- [ ] Select stdio versus Streamable HTTP.
- [ ] Validate identity and ownership server-side.
- [ ] Bound outputs and handle errors.
- [ ] Test protocol compatibility and security.
- [ ] Keep MCP behind framework-neutral ports.

## 15. Next lesson — Session 038
**MCP Clients, Composition and Enterprise Integration**
- Client discovery and capability caching.
- Connecting to multiple MCP servers.
- Server aggregation and gateway design.
- Authentication delegation and token boundaries.
- Resource subscriptions and notifications.
- Tool namespace collisions and capability filtering.
- Multi-server reliability and partial outages.
- Build a multi-server MCP client and policy router.

**Practical objective:** Connect an agent to several independently governed MCP servers without leaking credentials, overwhelming the model with tools or losing traceability.
