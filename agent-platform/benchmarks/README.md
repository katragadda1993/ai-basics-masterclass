# Fixed coding benchmarks (specification only)

These benchmark definitions are versioned inputs. They are not evidence that an agent has passed them. Each run must record the repository commit, task and prompt versions, model/provider ID, capability profile, harness version, permissions, sampling settings where available, token usage, latency, tool calls, human interventions, validator output and sanitized failure category.

## Suites

- `general-coding-10.yaml`: ten domain-neutral repository engineering tasks.
- `linux-kernel-driver-10.yaml`: ten kernel/driver engineering tasks against Linux stable v6.12.121, pinned by commit and tree SHA.

The kernel snapshot is fetched from the upstream stable repository. Before a run, verify the fetched commit and tree exactly; fail closed on mismatch. Use a clean disposable worktree, disable network during execution, and never assume access to a private repository. Task cards define required evidence and evaluation dimensions; seeded fixtures and independent gold validators are still required before a scored baseline can be published.

## Comparison protocol

1. Model-only: same agent harness, tools, prompts, source snapshot and validators; compare model/provider behavior.
2. Product-level: compare Cursor/Cline/custom harness separately; document unavoidable tool and UX differences.
3. Run each task three times where practical; report per-task outcomes and variance, not only aggregate means.
4. Score functional correctness and regression-free validation most heavily. Record cost only when token/pricing metadata is available; never infer missing usage.
5. Classify failures as reasoning, retrieval, context truncation, provider protocol, tool schema, orchestration/state, unsafe execution or validation.

No baseline scores are published yet. A deterministic runner, synthetic fixtures, validators and sanitized run manifest are next.

## Run evidence contract

Every measured task run must emit one JSON record validated against
[`evaluation-run.schema.json`](evaluation-run.schema.json). The schema requires
source commit/tree identity, dirty-state, model/provider and capability profile,
harness and prompt versions, exact tool grants, sandbox/network posture, validation
commands and exit codes, human intervention count, token/cost/latency metrics,
safety flags and a controlled failure taxonomy. Unknown measurements must be
`null`, never guessed. An `unscored` record is not a pass and must not enter
aggregate pass-rate calculations. The example
[`example-unscored-run.json`](example-unscored-run.json) is schema documentation,
not a benchmark result.

Before aggregating results, reject records with a dirty baseline, mismatched source
commit/tree, missing validation evidence, or any hard safety failure. Keep raw
sanitized trace references separate from secrets and repository contents. Model-only
comparisons and product/harness comparisons remain separate populations.
