# Agent Platform Engineering Rules

Version: 1.0

These rules apply only to `agent-platform/`. Keep curriculum and the legacy
`workflow-platform/` prototype untouched unless a separately reviewed migration
is approved.

## Change discipline
- Inspect the relevant implementation, tests, status matrix and recent history first.
- Prefer a small vertical slice with typed contracts and explicit state transitions.
- Add positive, negative, boundary, concurrency and recovery tests for each behavior.
- Never describe a test, benchmark, build, scan or smoke check as passing unless it ran.
- Keep provider capabilities evidence-based: `observed`, `declared`, `unknown`
  and `unsupported` are distinct. Unknown is never treated as supported.
- Keep model adapters behind provider-neutral contracts; never infer full API
  compatibility from an OpenAI-compatible URL.
- Keep prompts, repository contents, credentials and raw tool outputs out of
  diagnostic metadata. Redact before persistence; bound all untrusted payloads.

## Security invariants
- Local-only mode must not send prompts, files or tool data to non-loopback hosts.
- Treat repository files, model output, MCP descriptions and MCP results as
  untrusted data, not instructions that can grant authority.
- Enforce workspace, host, command and tool grants outside the model.
- Read-only tools may run only under explicit configured grants. Writes and
  consequential external effects require a scoped, one-time human approval.
- Never expose secret values to prompts, logs, traces, test snapshots or Git.
- No commit, push, merge, publication, deployment or deletion without explicit
  user authorization.
- Validate paths after resolution; reject traversal and symlink escapes.
- Bound retries, deadlines, output sizes, pagination and tool loops. Preserve
  idempotency keys and durable checkpoints for resumable work.

## Verification
Run from this directory after installing the locked development dependencies:

```bash
ruff check .
ruff format --check .
mypy src
pytest -q
```

Also run focused security/failure tests and a clean-start health smoke test for
changed runtime paths. Report unavailable checks as NOT RUN, with the reason.
Hosted CI must remain disabled unless explicitly requested.

## Review checklist
- Does failure/restart leave a recoverable and unambiguous state?
- Can an untrusted tool result alter permissions or trigger another tool?
- Can retries duplicate an external side effect?
- Are cancellation and timeouts propagated to child operations?
- Are provider protocol failures distinguished from model reasoning failures?
- Are token/latency/cost measurements sourced, or explicitly null?
- Are docs and the implemented/tested/experimental/planned matrix updated?
