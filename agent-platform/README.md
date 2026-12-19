# Local Agent Platform — security core

This folder contains the standalone product implementation. The current deliverable is an **early MCP security-core and provider-integration slice**, not a complete installable application.

## Current implementation

- Typed Python package and pinned direct dependencies.
- MCP stdio subprocess adapter and experimental legacy/stateless Streamable HTTP adapters.
- Exact endpoint host allowlisting; HTTPS for remote hosts; literal loopback-only cleartext HTTP for local fixtures.
- Central MCP invocation gate with schema validation, exact grants, argument-bound approval tickets and mandatory pre-write audit intent.
- Deterministic tool catalog and catalog-bound approvals.
- Credential-free GitHub-shaped MCP fixture (not the official GitHub MCP server).
- Provider-neutral chat/tool-call contracts, deterministic mock provider and bounded stream chunk assembler.
- Native Ollama non-streaming and NDJSON streaming adapters. Both are loopback-only; neither executes tools.
- Metadata-only diagnostic trace schema and bounded capability-probe orchestration.
- General coding and Linux kernel/driver benchmark manifests; no measured benchmark baseline yet.

## Install and run focused tests

Requires Python 3.11+ and pip.

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
pytest -q
```

Windows activation: `.venv\\Scripts\\activate`.

The GitHub-shaped fixture is local-only; it is **not** the official GitHub MCP server and does not configure GitHub access.

## Local Ollama streaming

`agent_platform.ollama_streaming.stream_chat` consumes bounded NDJSON from Ollama's native `/api/chat` endpoint and returns a strict provider-neutral assistant turn. It checks chunk count, per-line bytes, total bytes, malformed JSON, incomplete streams and transport failures. Tool calls are normalized only; the shared invocation gate must still authorize and execute them.

```python
turn = await stream_chat(
    config=OllamaConfig(),
    model="qwen3",
    messages=[{"role": "user", "content": "Inspect this change."}],
)
```

Focused tests:

```bash
pytest -q tests/test_ollama_provider.py tests/test_ollama_streaming.py
```

The stream adapter currently assembles the complete turn before returning; incremental UI token delivery and tool-call continuation are not yet wired. No live Ollama request or local test execution has been performed in the repository connector environment.

## Security boundary

MCP tool annotations and descriptions are untrusted metadata. The host never grants access from those fields. An operator must classify each tool using operator-owned risk overrides; tools default to write. Grants are exact to operator, server ID, tool name and risk. Write calls require an argument- and catalog-bound approval ticket and a durable pre-call audit intent. The adapter never runs model-proposed tools directly.

The Ollama adapters accept only literal loopback HTTP IP addresses. They reject hostnames, remote addresses, URL credentials and query/fragment components. This local endpoint policy does not establish that all data flows in a future application are local-only; that guarantee still needs application-wide tests.

## Known limitations

- No web UI, task engine, complete model gateway, Docker deployment, VS Code extension or native execution sandbox.
- MCP OAuth, authenticated approval UI, CSRF protection, durable user grant management, resources/prompts, subscriptions and reconnect supervisor remain incomplete.
- The 2026-07-28 stateless MCP HTTP adapter is experimental and is not wired into a default production factory; DNS resolution/pinning and MRTR remain outstanding.
- Dependency versions are pinned directly, but a generated transitive lockfile and SBOM are not yet available.
- Ollama streaming is buffered to a bounded normalized turn; streaming UI, tool continuation and live provider capability probes are not wired.
- No runtime tests, live Ollama smoke test, clean-install test or full quality gate has run in this environment.

No hosted CI configuration is added. Do not infer deployment readiness from the presence of the package core.
