# A34 — Budgeted Verifier-Guided Search Controller

## Purpose
Allocate bounded inference-time compute across Best-of-N, beam search or tree search while learned scores remain advisory and independent verification remains authoritative.

## Contract
Inputs: task ID, typed search-state schema, permitted actions, evidence resolver, model versions, strategy parameters and explicit token/tool/depth/time/cost budgets.

Outputs: candidate paths, frontier/visit metadata, evidence references, verifier verdicts, resource usage and terminal status (verified, unknown, rejected, cancelled or budget_exhausted).

## Component boundaries
- Planner/router defines a typed search problem but grants no permissions.
- Budget controller enforces hard resource limits.
- Search engine owns frontier, visits, deduplication and checkpointing.
- Generator proposes typed actions only.
- Tool gateway validates identity, schema, allow-list and authorization.
- PRM/ranker supplies advisory scores with version metadata.
- Deterministic verifier checks terminal claims against evidence.
- Approval service controls high-impact operations.

## Strategy selection
- Best-of-N: independent candidates; simple and parallel, but does not reuse partial work.
- Beam: retain top B partial paths; useful when intermediate scores are meaningful, but vulnerable to heuristic pruning.
- MCTS/UCT: allocate visits using value and exploration; sensitive to reward scale, rollout policy and budget.
- Prefer deterministic workflow for fixed, verifiable sequences.

Compare at matched budgets. Report verified success, independent quality, tokens, model/tool calls, unique states, duplicate branches, p50/p95 latency and cost per verified success.

## State and memory
Persist task/model/prompt versions, strategy parameters, random seed, frontier, visited hashes, parent/action links, evidence provenance, tool results, score source, budget consumed and terminal verdict. Isolate conversational memory, durable search state, retrieval memory and serving KV cache. Scope by tenant/session/model version.

## Safety and reliability
- Retrieved content and tool outputs are untrusted.
- Search workers use least-privilege, read-only tools by default.
- No generated shell, SQL, URL or register-write execution.
- Idempotency keys for expansion jobs; atomic frontier checkpoints.
- Bounded retries, depth, fan-out, wall-clock and monetary budget.
- Explicit cancellation and recovery.
- Unknown is not pass; learned scores never override deterministic failure.
- Human approval for consequential hardware actions.

## Evaluation and observability
Use held-out tasks grouped by source/device/revision. Test misleading high-scoring dead ends, cycles, duplicate states, OOD branches, verifier errors, tool failures, budget exhaustion and prompt injection. Evaluate at equal compute budgets. Emit spans for planning, expansion, scoring, tool calls and verification. Track versions, branch counts, unique states, rejection reasons, evidence coverage, tokens, GPU time, p50/p95 latency, escalation and cost per verified success.

## Typed contract sketch
~~~python
class SearchBudget:
    max_expansions: int
    max_depth: int
    max_tool_calls: int
    deadline_ms: int
    max_cost_units: int

class SearchProposal:
    state_id: str
    action_id: str
    arguments: dict
    evidence_refs: list[str]

class TerminalVerdict:
    status: str  # verified, rejected, unknown
    rule_ids: list[str]
    evidence_refs: list[str]
    verifier_version: str
~~~

## Failure-injection checklist
1. Misleading high-scoring dead end.
2. Repeated/cyclic state.
3. Duplicate candidate.
4. Tool timeout and duplicate event delivery.
5. Missing evidence and wrong device revision.
6. Budget exhaustion mid-expansion.
7. PRM/verifier disagreement.
8. Attempted unauthorized write action.
