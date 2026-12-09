# Product progress

## Session 13 — provider capability discovery

- Added `GET /providers/ollama/status` to report server reachability, observed version and installed model names.
- Capability reporting is deliberately conservative: non-streaming chat generation is exposed; native tool execution is explicitly false; structured output remains `not_negotiated` rather than being assumed.
- Added two mocked provider tests for successful discovery and malformed version responses.
- No external action adapter was added. Provider output remains text and cannot directly invoke tools.

## Session 12 — local model adapter

- Added `provider.py` with a local-only Ollama adapter, model discovery and bounded non-streaming generation.
- Added explicit API endpoints for model listing and generation; demo workflows remain deterministic and do not contact the provider.
- Added six provider unit tests for loopback policy, endpoint path/query rejection, input bounds and model-name validation.
- Documented setup and the provider API. No cloud fallback exists.

## Session 11 — initial runnable product slice

- Added FastAPI service, SQLite task/event persistence, task submission/history API and browser UI.
- Added deterministic demo research and planning handlers. Demo research explicitly states that it queried no sources.
- Added optional idempotency key handling and startup recovery of interrupted running rows.
- No external side effects are available.

## Verification status

Source files were reviewed through repository reads. Runtime installation, automated tests, HTTP smoke tests and live inference have **not** been run in this session. Do not label this deployment-ready until those checks pass.

## Next sequence

1. Run all tests in a Python 3.11+ environment and add CI-independent local smoke script.
2. Add durable worker claims, leases, checkpoints, cancellation and retry limits.
3. Implement source retrieval/evidence validation before calling research end-to-end.
4. Add approvals/audit UI before any consequential integration.
5. Add isolated software workspace workflow and test/review loop.
6. Add browser, data, document, planning and orchestration workflows incrementally.

## Design review

- Deterministic handlers are preferred over multi-agent delegation until evaluation shows a measurable quality gain.
- Capability discovery must report observed behavior, not infer features from a model name or server version.
- Tool calling remains disabled at the provider boundary. A future implementation must validate every proposed tool call against a fixed schema and permission policy.
- Retrieved content remains untrusted data; it cannot change policy, endpoint allowlists or permissions.
- Startup requeue is a minimal recovery behavior, not a full lease protocol; duplicate execution protection remains a required follow-up.
