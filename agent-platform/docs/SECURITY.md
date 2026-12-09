# Security model

## Current scope

The initial slice exposes a loopback-oriented health API only. It does not execute shell commands, read arbitrary workspace paths, invoke models, connect MCP servers or perform external side effects.

## Required controls before enabling tools

- Authenticate users before any non-loopback deployment.
- Bind tools to explicit workspace roots; reject traversal and symlink escapes.
- Execute untrusted repository code in an isolated sandbox with resource and network limits.
- Treat model output, repository content, MCP metadata and tool responses as untrusted.
- Enforce authorization outside the model; never infer permission from a model plan.
- Keep credentials in an OS keychain or dedicated secret store; redact logs and traces.
- Require exact, scoped approval for writes and consequential actions.
- Make local-only egress restrictions enforceable and test them.
- Record security-relevant actions in an append-only audit trail.

## Threats to test

Prompt injection, malicious repository instructions, malicious MCP server metadata, confused-deputy attacks, path traversal, command injection, SSRF, credential leakage, replayed approvals, duplicate side effects and denial of service.
