# Platform session log

## 2026-12-09 — Approval payload resource bounds

### Delivered
- Canonical approval payload serialization is now bounded to 64 KiB UTF-8 after serialization.
- Strict JSON serialization rejects NaN and infinities.
- The same validator is used when creating and re-reading persisted approvals.
- Approval list results are integrity-checked again after expiry transitions, closing a read/transition gap.
- Added regression tests for an oversized single field, aggregate payload growth and non-finite numbers.
- README documents the new bound, tests and remaining database-integrity limitation.

### Design cases
1. A single field approaches the per-string limit: aggregate byte bound remains authoritative.
2. Many individually valid fields exceed the total budget: creation fails before SQLite insert.
3. A persisted row is oversized or malformed: inspection and decisions fail closed.
4. A request contains NaN or infinity: strict JSON serialization rejects it.

### Trade-off
A 64 KiB cap is ample for reviewable action metadata while limiting database growth and API response amplification. Large documents should be referenced by a scoped artifact identifier and digest, not embedded in approval payloads.

### Verification
- Source changes and documentation were committed and fetched from GitHub.
- Regression tests were added but not executed in this session.
- Docker, API integration and browser smoke tests were not run.
- No CI configuration was added.

### Remaining approval requirements
Approval records still do not authorize execution. Authenticated operator identity, server-side authorization, exact-digest revalidation at dispatch, atomic one-time consumption, adapter idempotency and crash recovery around external dispatch are required before consequential adapters are connected.
