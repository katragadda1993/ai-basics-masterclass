# Security model

## Current scope
The initial app provides a loopback-oriented web UI, Ollama client and task history. It does not execute shell commands, read arbitrary workspace paths, invoke models on behalf of MCP tools, connect configured MCP servers automatically, or perform external side effects.

The MCP configuration API is declarative CRUD only. It never launches a process, opens a network connection or grants tool permissions. It checks the direct peer address for loopback. For browser-originated requests, it requires an HTTP Origin with a loopback IP address and an authority (including port) exactly matching Host; credentials, paths, queries and fragments are rejected. Requests without Origin remain available to local CLI clients. This is defense in depth, not authentication. Keep the service bound to 127.0.0.1 and do not expose it through a reverse proxy. In particular, do not configure a proxy to rewrite the direct peer address to loopback or trust forwarded headers as proof of a local user.

## Required controls before enabling tools
- Authenticate users before any non-loopback deployment.
- Keep MCP configuration and lifecycle separate; a saved server is not connected and has no tool grants.
- Bind tools to explicit workspace roots; reject traversal and symlink escapes.
- Execute untrusted repository code in an isolated sandbox with resource and network limits.
- Treat model output, repository content, MCP metadata and tool responses as untrusted.
- Enforce authorization outside the model; never infer permission from a model plan.
- Keep credentials in an OS keychain or dedicated secret store; redact logs and traces.
- Require exact, scoped approval for writes and consequential actions.
- Make local-only egress restrictions enforceable and test them.
- Record security-relevant actions in an append-only audit trail.

## Stdio environment hardening

A stdio server inherits a process environment. Environment entries configured through the registry are references to host environment variables, not secret values. The registry rejects variables that can replace runtime loading or interpreter startup behavior, including dynamic-loader variables with LD_ or DYLD_ prefixes, Python path/home overrides, Node options, shell startup hooks and related loader controls. Application credentials such as a service token remain configurable through a safe environment-variable reference.

This is defense in depth, not a complete subprocess sandbox: the executable and its arguments still require explicit operator allowlisting, and the child process must run with a restricted filesystem and network policy. A future credential broker should pass only per-server scoped credentials rather than broad parent-process secrets.

## Threats to test
Prompt injection, malicious repository instructions, malicious MCP server metadata, confused-deputy attacks, path traversal, command injection, SSRF, credential leakage, replayed approvals, duplicate side effects, cross-origin browser requests and denial of service.
