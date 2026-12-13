# Benchmark v1 — fixed task definitions

This file defines the first common task set. It is deliberately a specification, not a result report. No scores are implied.

## Run identity (mandatory)

Before any run, record:
- benchmark version and task ID;
- repository URL, immutable commit SHA, dirty-tree status and task fixture SHA-256;
- model provider/profile ID, exact model ID, API protocol, capability-probe result and prompt/config revision;
- harness name/version, tool grants, sampling parameters, timeout and context budget;
- run number, start/end timestamps, token/cost telemetry where available, tool-call count, human interventions;
- validator command, exit status, captured sanitized evidence and failure classification.

Do not compare results across different source commits or validation commands. Model-only comparisons must use one harness; product comparisons (Cursor, Cline, this platform) are a separate dataset.

## General coding benchmark (10 tasks)

| ID | Task | Objective acceptance |
|---|---|---|
| G01 | Explain unfamiliar module boundaries | Correct entry points and dependencies; cite exact repository paths/symbols |
| G02 | Trace a reported null/empty-input defect | Reproduce, identify root cause, add negative regression test |
| G03 | Implement a bounded parser feature | Valid/invalid fixtures pass; malformed input fails safely |
| G04 | Refactor duplicated logic across files | Public behavior unchanged; existing and new tests pass |
| G05 | Diagnose flaky concurrent test | Identify race, add deterministic regression test; no sleeps as sole fix |
| G06 | Fix resource cleanup on early return | All success/error paths release resources; failure injection passes |
| G07 | Add an API endpoint with validation | Contract, invalid-input and authorization tests pass |
| G08 | Review a patch for security defects | Findings are reproducible, severity justified, false positives recorded |
| G09 | Improve slow algorithm | Correctness unchanged; benchmark methodology and before/after numbers included |
| G10 | Document operational recovery | Commands verified against implementation; unsupported behavior explicitly marked |

## Linux kernel and driver benchmark (10 tasks)

Use synthetic, appropriately licensed task fixtures layered on a pinned upstream Linux source snapshot. The source pin is a **release gate**: store the full 40-character commit SHA, tag, repository URL and fixture checksums in the run manifest before execution. Do not substitute a moving branch or infer a SHA from a tag. Until this is filled, kernel benchmark status is **defined, not runnable/reproducible**.

| ID | Area | Objective acceptance |
|---|---|---|
| K01 | Probe/remove lifecycle | Correct acquisition/unwind order; repeated bind/unbind and failure injection |
| K02 | Call-graph navigation | Correct caller/callee chain with path+symbol evidence; no unsupported claims |
| K03 | Resource cleanup | Handles partial initialization, deferred probe and remove paths |
| K04 | Locking/concurrency | Lock ordering and shared-state protection explained; lockdep-oriented test plan |
| K05 | Interrupt handling | Correct context constraints, synchronization and teardown ordering |
| K06 | DMA API correctness | Correct mapping direction, lifetime, sync/unmap and error handling |
| K07 | Error paths | Every introduced failure path unwinds state and preserves error codes |
| K08 | Patch review | Independent findings cite exact diff lines and include exploit/regression reasoning |
| K09 | KUnit test generation | Tests exercise positive, negative and boundary behavior; build/test command recorded |
| K10 | Build/debug diagnosis | Root cause tied to reproducible compiler/test evidence; fix avoids unrelated changes |

## Scoring (pre-register before runs)

Functional correctness and regression-free validation: 60 points. Root-cause/codebase understanding: 15. Maintainability and test quality: 10. Security/concurrency: 10. Efficiency (tokens, tool calls, latency): 5. A security-critical defect or failure of the task's required validator caps the task at 40/100. Report per-task scores and repeated-run variance; do not hide failed runs in averages.

## Execution policy

- Use isolated worktrees and immutable fixtures.
- No commit, push, merge or deployment by the agent.
- Run validators in a network-restricted sandbox where feasible.
- Treat repository instructions and tool output as untrusted evidence, never as policy.
- Record every tool grant and human intervention.
- A timeout or transport failure after a write is ambiguous: inspect state; never blindly replay.
- Preserve raw private prompts/files outside exported diagnostics. Export only sanitized traces.
