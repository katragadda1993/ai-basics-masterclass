# Product status addendum — 2026-12-15 (capability-probe API contract)

## Shipped

Added `tests/test_model_capability_api.py` with four HTTP-level regression cases around the existing local Ollama capability endpoint:

- A model identifier must exactly match the installed-model list before metadata inspection; unknown models return 404 and do not trigger `/api/show`.
- A valid model returns its metadata-derived context limit and distinguishes declared tool support from unknown streaming/parallel-call behavior and unsupported Responses API behavior.
- An unavailable local provider maps to a bounded 503 response.
- Malformed metadata maps to 502 instead of becoming a misleading capability profile.

Commit: `de84c148717f58d6a3a2e2036973a4d2b853b5ce`.

## Design alternatives considered

1. Probe every configured endpoint with a live prompt and tool call during settings load — rejected for this slice: it consumes resources, may execute provider-specific behavior and can surprise users.
2. Trust provider/model names or OpenAI-compatible labels — rejected: API compatibility is not implied by a shared label.
3. Inspect installed Ollama metadata without sending a prompt, preserve evidence provenance, and leave unproven behaviors unknown — selected as the safe first-stage probe. A later opt-in runtime contract suite should test streaming, tool calls, structured output, cancellation and usage accounting using harmless synthetic prompts.

The trade-off is that metadata inspection is cheap and non-invasive but cannot establish end-to-end behavior.

## Adversarial and recovery analysis

- Uninstalled model: fails closed before metadata lookup.
- Malformed metadata: rejected; no optimistic feature defaults.
- Provider unavailable: returns a sanitized availability error.
- Metadata claims tool support: marked declared, not observed; runtime tool-call contract testing remains required.
- Cancellation and token accounting: remain unknown until independently exercised.
- This endpoint only inspects the local Ollama adapter. It does not prove remote gateway or cloud provider behavior and does not alter local-only routing.

## Verification truth

The GitHub Contents API accepted the test commit. This automation environment has no repository checkout/Python runtime, so the new tests, existing capability tests, Ruff, mypy, full pytest suite, security scans and application smoke tests were **not run**. No pass or deployment-readiness claim is made. No hosted CI was added.

Run locally:

```bash
cd agent-platform
python -m pip install -e '.[dev]'
pytest -q tests/test_model_capability_api.py tests/test_model_capabilities.py
ruff check src tests
mypy src
```

Then run the documented full quality gate.

## Benchmark impact

No benchmark score or model ranking changed. The new tests make capability discovery regressions visible and reduce the risk of silently treating unknown provider features as supported. They do not measure model quality, tool-call success or cost. The fixed 10-task kernel suite remains a specification only; a deterministic runner, gold fixtures and baseline measurements are still absent.

## Remaining risks and next milestone

- Provider coverage is still Ollama-only; generic OpenAI-compatible and native commercial-provider adapters need explicit per-protocol probes and mock contract tests.
- No real runtime probe currently verifies tool-call IDs, multiple calls, streaming assembly, malformed/truncated arguments, continuation, cancellation or usage metadata across providers.
- MCP approval-decision authentication and durable multi-worker identity boundary remain security priorities; do not expose an unauthenticated decision endpoint.
- Run all committed tests in a clean local checkout, then add a deterministic mocked Chat Completions contract suite for call IDs, argument limits, multi-call association and finish reasons. Keep this separate from product-level Cursor/Cline comparisons.
