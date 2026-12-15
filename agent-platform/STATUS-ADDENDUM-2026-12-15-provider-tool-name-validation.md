# Product status addendum — 2026-12-15 (provider tool-name validation)

## Shipped

Hardened the provider-neutral Chat Completions response normalizer in `src/agent_platform/models/protocol_contract.py`:

- Tool/function names must be non-empty strings no longer than 256 characters.
- ASCII control characters (including NUL, CR, LF and DEL) are rejected before tool dispatch.
- Added regression cases for control characters and overlong names in `tests/test_model_protocol_contract.py`.

Commits:
- Implementation: `a0a60fa2adf18bfd6bbbc7b9955938830660981f`
- Regression tests: `c115fb8954f0ea86c43146d59494be32b7abc62b`

Both files were fetched again from GitHub after the writes. Implementation blob: `ddbf41a126d026b4b7c63bfa625e4d9d927308d5`; test blob: `0e291b63673d9ea5f0b37056ebee16ac9221c78d`.

## Alternatives considered

1. Pass provider tool names through unchanged and rely on downstream lookup — rejected because control characters can poison logs, traces and diagnostics even if the final lookup rejects them.
2. Restrict names to one provider-specific regular expression — rejected because providers and MCP tools may legitimately use different printable naming conventions.
3. Apply a bounded printable-name check at the shared normalization boundary, then still require exact catalog lookup and policy authorization later — selected.

This is input hygiene, not authorization: the tool registry and permission layer must still reject unknown names and unauthorized actions.

## Failure and adversarial cases

- Empty, non-string, oversized or control-character names fail closed.
- A syntactically valid name that is not in the active task-scoped catalog must still be rejected downstream.
- A malicious tool description or output remains untrusted and is not made safe by this validation.
- No write or external side effect is authorized by the model response parser.

## Verification

- GitHub accepted both commits.
- Both updated files were re-fetched and their blob SHAs verified.
- Python tests, Ruff, mypy, dependency/security scans and app smoke tests: **not run** because this run has no local checkout/runtime. Do not interpret the commits as passing tests.
- No hosted CI was added; no curriculum or `workflow-platform/` files were changed.

Run locally:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_model_protocol_contract.py
ruff check src tests
ruff format --check src tests
mypy src
```

## Benchmark impact and remaining risk

No model score, benchmark result or token-efficiency claim changed. This adds a deterministic negative case to the shared provider contract suite. End-to-end provider behavior, authorization against the active catalog, and runtime regression status remain unverified here.

## Next milestone

Continue the existing MCP approval security work: complete the authenticated local operator identity and CSRF/Origin boundary before enabling any approval-decision route. In parallel, implement a wire-level mock for MCP 2026-07-28 stateless Streamable HTTP and run the provider contract suite in a real clean checkout.
