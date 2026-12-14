# Product status addendum — 2026-12-14 (provider tool-call contract hardening)

## Shipped

Hardened the provider-neutral Chat Completions normalizer in `src/agent_platform/models/protocol_contract.py`:

- Require each normalized Chat Completions tool call to declare `type: "function"`. Previously the normalizer ignored the discriminator and accepted a structurally function-shaped object with an unknown or malformed type.
- Bound a single assistant turn to 128 tool calls before parsing arguments. This prevents an untrusted or malformed provider response from causing unbounded per-turn JSON parsing and downstream dispatch preparation.
- Added regression tests for unknown, missing, non-string tool-call types and the 128-call boundary.

Commits:
- `efebfb60281015970e531fcc4041940f47ce0c45` — protocol validation
- `53122c0b4e1824800a0bf07d5019492e3e6b4757` — regression tests

## Design review

Alternatives considered:
1. Continue accepting any discriminator while relying on the nested `function` object — rejected because it accepts malformed provider protocol variants.
2. Reject all tool calls from providers that omit the discriminator — selected for the Chat Completions-shaped contract; adapters for other protocols must normalize their native format explicitly before reaching this boundary.
3. Accept an unbounded number of calls and rely on downstream timeouts — rejected because the parser and validation work happens before execution deadlines can constrain it.

The 128-call ceiling is a defensive product limit, not a claim about a provider's maximum. It should be revisited only with a documented workload and memory/latency measurements. It does not replace per-tool argument-size limits, schema validation, permissions or approval checks.

## Adversarial and recovery analysis

- Malformed discriminator: rejected before tool invocation.
- Oversized call list: rejected before JSON argument parsing.
- Truncated or non-object arguments: existing fail-closed JSON/object validation remains in force.
- Duplicate call IDs and mismatched tool-result association: existing regression coverage remains in place.
- Provider retries: this normalizer does not retry. A malformed response must be classified as a provider-protocol failure and must not be replayed as a tool action.
- Remaining gap: per-argument byte/structure limits and end-to-end provider adapter integration still need runtime tests. Tool names must still be checked against the selected task catalog and permission layer after normalization.

## Verification truth

The GitHub contents API accepted both commits. This run has no local repository checkout or Python execution environment: a clean clone attempt failed because the runtime could not resolve GitHub. Therefore pytest, Ruff, mypy, dependency/security scans and app smoke checks were **not run**. The tests are committed but unexecuted. No benchmark pass, deployment readiness or production-readiness claim is made. No hosted CI was added.

## Benchmark impact

No score or model ranking changed. The change improves the input boundary shared by every future provider adapter; it should reduce malformed tool-call acceptance and bound parser work. Quantitative impact remains unmeasured. Re-run the same fixed general and kernel benchmark tasks after runtime integration; do not attribute task-success gains without results.

## Next concrete milestone

Obtain a clean local checkout and run the focused provider protocol tests plus the complete quality gate. Then add bounded argument payload limits and adapter-level mocked contracts, followed by the MCP approval-boundary acceptance suite. Keep the authenticated human-approval decision API disabled until identity, CSRF and durable audit requirements are met.
