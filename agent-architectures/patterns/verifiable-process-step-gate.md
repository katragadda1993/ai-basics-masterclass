# A33 — Verifiable Process and Step-Gate

## Purpose
Combine typed evidence, deterministic rule checkers, optional process reward models (PRMs), outcome verification and human review. A learned score is advisory; it cannot override a deterministic hard failure or authorize a consequential action.

## Contract
Input: task ID, immutable evidence references, device/tenant/revision scope, specification version, ordered typed steps and verifier policy.
Output: per-step pass/fail/unknown, rule/checker version, evidence references, first failure, optional PRM score with model version, final outcome status and approval record.

## Flow
1. Validate identity, scope and schema.
2. Resolve immutable evidence references.
3. Generate a typed plan; do not accept free-form claims as verified.
4. Segment candidate work into declared atomic steps.
5. Run deterministic checkers for formally specified properties.
6. Optionally score ambiguous steps with a versioned PRM; record uncertainty.
7. Merge evidence without collapsing unknown into fail or pass.
8. Apply first-failure/dependency policy.
9. Run final outcome verification.
10. Escalate unknowns, conflicts and high-impact conclusions to a human.

## Typed result
```json
{
  "status": "pass | fail | unknown",
  "rule_id": "AXI-RESP-004",
  "evidence_refs": ["trace://capture/sha256:..."],
  "checker_version": "axi-checker-2.1",
  "spec_revision": "declared-revision",
  "explanation": "Short, evidence-linked reason"
}
```

## Agent patterns
- Deterministic workflow: schema, evidence, checks, aggregation and audit.
- Single agent/tool use: read-only summaries and allow-listed verifier invocation.
- Router-specialist: protocol/domain-specific checker selection.
- Planner–executor–verifier: typed plan, bounded execution, independent verification.
- Supervisor–worker: parallel independent checks with explicit merge semantics.
- Event-driven: idempotent evidence-arrival and verification-complete events.
- Human-in-the-loop: adjudicate unknowns and approve consequential actions.

## Boundaries and state
Planner proposes; executor runs bounded tasks; checker verifies only declared rules; PRM ranks but does not authorize; approval service owns consequential permissions. Persist evidence hashes, device and revision scope, specification/checker/model versions, step dependencies, verdicts, timestamps and reviewer decisions. Keep conversational memory, durable verification state and hardware credentials separate.

## Security and reliability
Untrusted trace text is data, never instructions. Use typed schemas, allow-listed tools, least privilege and read-only defaults. No PRM- or LLM-triggered hardware writes. Idempotent jobs, deadlines, bounded retries, durable checkpoints and immutable audit events are required. Cache only by evidence hash + revision + checker/spec version.

## Evaluation and observability
Measure step accuracy, first-failure localization, unknown rate, evidence coverage, checker mutation-test coverage, PRM calibration/disagreement, final task success, human escalation, per-step latency and cost per accepted task. Slice by device revision, protocol, fault class and evidence quality. Preserve a protected test set.

## Trade-offs
Deterministic checkers are inspectable but narrow; PRMs generalize but are probabilistic; human review handles ambiguity but costs time. Use each only for the claims it can defensibly assess.

## Failure tests
- Missing or cross-device evidence returns unknown/rejects scope.
- A correct final answer cannot erase an earlier failed step.
- Unknown is never silently coerced to pass.
- Checker version/spec mismatch blocks evaluation.
- Prompt injection inside trace text cannot invoke tools.
- Replayed events do not duplicate side effects.
- PRM high score cannot bypass a hard verifier failure.
