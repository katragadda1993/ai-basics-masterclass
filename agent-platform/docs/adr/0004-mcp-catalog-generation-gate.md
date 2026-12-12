# ADR-0004: Serialize MCP catalog generations with dispatch

- Status: Accepted for the upcoming live lifecycle-manager implementation
- Date: 2026-12-12

## Context

The invocation host binds one-time approvals to a deterministic catalog fingerprint and rechecks that fingerprint after consuming an approval. This closes the race where a catalog refresh happens while the durable approval store is awaited. It does **not** make the final check and remote dispatch atomic: a refresh can still happen after the check and before or during transport dispatch.

The catalog currently exposes synchronous update/invalidate methods, while transport calls are asynchronous. A lock added only inside MCPHost would be ineffective because lifecycle code can mutate CatalogCache without acquiring it.

## Decision

The lifecycle manager must own a per-server asynchronous generation gate. All operations that can replace or invalidate a server catalog must acquire that server's exclusive gate. An invocation must:

1. Acquire the server gate.
2. Read the current connection generation and catalog fingerprint.
3. Validate the exact JSON argument snapshot and current local grant.
4. Consume an approval bound to server, tool, arguments, catalog fingerprint and risk/policy version.
5. Recheck connection generation and catalog fingerprint.
6. Hold the gate through dispatch initiation and completion, then release it in a cancellation-safe finally block.

A refresh/disconnect waits for active invocations on that server; unrelated servers remain independent. The manager must not hold a process-global lock across network I/O.

For long-running calls, the product must define a maximum lease duration and disconnect behavior. Cancellation must release the lease even if the remote operation continues; an ambiguous remote write must never be retried automatically.

## Alternatives

1. **Post-consumption recheck only** — already implemented as an incremental mitigation, but leaves a final check/dispatch race.
2. **Per-server async generation gate** — selected for lifecycle integration; serializes refresh and dispatch without blocking unrelated servers.
3. **Global lock around all MCP calls** — rejected because one slow server would block all other integrations and create a denial-of-service bottleneck.

## Required tests before claiming closure

- Pause invocation after final validation; attempt catalog update and prove it cannot publish a new generation until dispatch releases the gate.
- Prove a different server can refresh and invoke concurrently.
- Cancel while waiting for the gate and while dispatch is active; assert no leaked lock/lease.
- Disconnect during an active call; ensure new calls fail closed and no stale connection is reused.
- Simulate transport timeout after a remote write may have committed; verify no automatic retry and require fresh approval.
- Verify the approval is invalid after catalog generation or policy version changes.

## Consequences

This decision is not implemented by the current host/catalog primitives. Do not describe the approval/catalog race as fully closed until the lifecycle manager owns every catalog mutation path and the tests above pass. The current post-consumption fingerprint recheck remains useful defense in depth.


## Implementation audit — 2026-12-12

A follow-up source inspection confirmed that `MCPManager` already has per-server locks, but they currently serialize only `start()` and `stop()`. They do not protect catalog mutation or `MCPHost.invoke()`; the ADR's selected gate is therefore not implemented by those locks. Do not count the existing lifecycle locks as partial dispatch serialization.

The next change must make the manager the sole owner of the catalog and invocation path (or inject one shared gate into every mutation and invocation path). A manager-only lock is insufficient while callers can update `CatalogCache` directly. Preserve cancellation-safe release, avoid holding a global lock across transport I/O, and expose no public unguarded mutation path after integration.

Audit outcome: no source changed in this review; no runtime tests executed. This clarification prevents a false-positive security claim and makes the integration boundary explicit.


## Implementation update — 2026-12-12

MCPManager now uses its per-server lock as a generation lease across startup catalog publication, refresh_catalog(), managed invoke() (including approval consumption and transport completion), and successful-stop invalidation. It can bind one CatalogCache and an MCPHost using that exact instance. Independent server IDs remain independently locked. Tests were added for refresh blocking behind an active dispatch and fail-closed disconnected invocation.

This is partial implementation, not full closure. CatalogCache.update() and invalidate() remain public synchronous methods; direct callers can bypass the manager lease. All product call sites must be routed through the manager, and the cache mutation surface must be encapsulated before claiming closure. Tests have not been executed in this session.
