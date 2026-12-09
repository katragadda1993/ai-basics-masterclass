# Local quality gates

Hosted CI is intentionally not enabled.

Before merging a feature, run:

```bash
ruff check .
ruff format --check .
mypy src
pytest --cov=agent_platform --cov-branch
```

Also run the feature's integration, negative, security and failure-recovery tests. Record commands and actual outcomes in the change report. A green unit-test suite alone is not a production release gate.

## Release gates (not yet satisfied)

- Clean installation from a fresh checkout.
- Dependency and license inventory plus vulnerability and secret scans.
- API compatibility and migration tests.
- Concurrency, cancellation, timeout and process-restart recovery tests.
- Sandbox escape and local-only network-egress tests.
- MCP malicious-server and approval-boundary tests.
- Reproducible evaluation benchmark with baseline results.
- Backup/restore, upgrade and rollback tests.
- Operator documentation and supported-environment matrix.
