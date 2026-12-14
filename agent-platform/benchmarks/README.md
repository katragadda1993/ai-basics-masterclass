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
