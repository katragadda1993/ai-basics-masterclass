# Product status addendum — 2026-12-15 (approval ledger directory hardening)

## Shipped

Hardened the persistent MCP approval ledger's containing directory:

- Create a new ledger parent with mode 0700.
- Reject a symlinked or non-directory parent before opening SQLite.
- Enforce mode 0700 on an existing dedicated parent directory.
- Added regression tests for permission tightening and symlink-parent rejection.

Commits:
- `244d38f868160304e6a53f1f016594bf46d96ffe` — implementation.
- `2eac1760090d915dccbe51bcb0f7ebca412e3b96` — tests.

## Why this boundary matters

The database file was already opened with no-follow semantics and chmodded to 0600. That protects its final path and contents, but a writable/shared parent can still allow another local account to replace or unlink the file, and SQLite may create journal files beside it. Approval state is authorization state; protecting only the leaf file leaves the directory boundary underspecified.

## Alternatives considered

1. Keep only file mode 0600 — insufficient against replacement/unlink via a writable parent.
2. Put the database in an OS-managed keychain or service-specific state directory — stronger platform integration, but adds platform-specific deployment and migration work.
3. Enforce a private dedicated directory and reject a symlinked parent — selected as a small Linux-first hardening step compatible with current SQLite storage.

The implementation changes the mode of an existing parent directory to 0700. Operators must therefore use a dedicated application data directory, not a shared directory containing unrelated files. A future installer should create and own a dedicated state directory explicitly.

## Adversarial / recovery cases

- Existing symlink parent: fail closed before SQLite opens.
- Parent is a regular file: fail closed.
- Existing permissive directory: tighten permissions to 0700.
- Database file symlink: existing O_NOFOLLOW check remains in place.
- Crash during normal SQLite transaction: existing transaction boundaries remain unchanged.
- Same-user malicious process: not prevented by Unix mode bits; process isolation and authenticated operator actions remain necessary.
- Windows portability: O_NOFOLLOW and POSIX mode semantics are platform-specific; current deployment target is Linux. Do not claim cross-platform parity.

## Verification truth

GitHub accepted both commits. No local checkout or Python runtime was available in this run, so pytest, Ruff, mypy, security scans and application smoke tests were not executed. These are source-verified changes only; no runtime pass or production-readiness claim is made.

Run:
```bash
cd agent-platform
pytest -q tests/test_mcp_approval_store.py
ruff check src/agent_platform/mcp/approval_store.py tests/test_mcp_approval_store.py
mypy src
```

## Benchmark impact

No model or agent benchmark score changes. This reduces one local filesystem attack surface around the durable approval ledger; it does not validate approval UI authentication, multi-user authorization or remote MCP behavior.

## Remaining risks / next milestone

- Enforce an authenticated operator identity for approval decisions; loopback access alone is not a complete identity boundary.
- Bind the exact approval summary to the persisted request and ensure the UI never displays secrets or untrusted markup.
- Exercise two-process approval decisions and crash/restart recovery on a clean local runtime.
- Add a deployment-owned state directory and migration guidance before supporting non-Linux platforms.
