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


## 2026-12-09 — Approval request quota

### Delivered
- Added a hard cap of 100 approval records per task.
- Made quota check plus insert atomic with SQLite `BEGIN IMMEDIATE`.
- Added a regression test that fills the quota, rejects the next request, and confirms the row count remains exactly at the limit.
- Updated README and product progress tracker.

### Design and failure cases
1. Repeated API submissions for one task cannot grow the task's approval list without bound.
2. Concurrent requests near the quota serialize at the SQLite write lock, avoiding a check-then-insert race.
3. Expired/decided records still count; expiry cannot be used to churn unbounded historical rows while retaining a large response.
4. Quota exhaustion fails before the approval insert and event write; no partial approval is created.

### Trade-off
The per-task cap bounds response amplification but is not a global database quota or rate limiter. Counting historical records means operators should create a new task for a new approval batch. Authentication and global rate limiting remain required before network exposure.

### Verification
- Source, test and documentation commits pushed and then scheduled for re-fetch verification.
- Regression test committed but not executed in this repository-only run.
- Docker and end-to-end checks not run; no CI configuration added.
