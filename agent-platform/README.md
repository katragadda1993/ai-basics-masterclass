# Agent Platform

A standalone, local-first agentic software product. This directory is intentionally separate from the AI learning curriculum and lesson examples.

> **Status: foundation scaffold.** This is not yet a production-ready release. Capabilities are marked honestly; security, reliability and release gates must pass before production claims.

## Product goals

- Repository-aware coding agent with inspectable plans, diffs, tests and review.
- Local-first model gateway (Ollama first; compatible vLLM and llama.cpp adapters planned).
- MCP host/client with server lifecycle, capability discovery, scoped permissions and approval gates.
- Web application, CLI and VS Code extension.
- Docker-isolated execution and explicitly configured native Linux execution.
- Durable tasks, resumability, audit events, traces and measurable evaluations.
- Domain-neutral workflows: coding, research, browser tasks, data analysis and document operations.

## Engineering principles

1. Deterministic policy and orchestration own permissions; the model never grants itself access.
2. Treat repository files, model output and MCP responses as untrusted input.
3. Local-only mode must be enforceable and tested, not just a UI preference.
4. Side effects require explicit, scoped approval.
5. Every feature needs acceptance criteria, positive and negative tests, documentation and a runnable example.
6. Never describe a feature as complete or production-ready until its release gates pass.

## Initial architecture

```text
agent-platform/
  src/agent_platform/
    api/             HTTP boundary
    core/            task state and orchestration
    models/          local/self-hosted model adapters
    mcp/             MCP host, registry and policy boundary
    tools/           scoped tool interfaces
    storage/         persistence and migrations
    security/        permissions, redaction and approvals
    evals/           reproducible task benchmarks
  tests/
  docs/
  scripts/
```

The first vertical slice is deliberately small: typed configuration, a health endpoint and a deterministic task API. Model execution, MCP invocation and repository writes will be added behind explicit policy boundaries and tested independently.

## Development setup

Requires Python 3.11+.

```bash
cd agent-platform
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
uvicorn agent_platform.api.app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/health`. The initial API does not contact external services.

Run quality gates:

```bash
python -m pytest
ruff check .
ruff format --check .
mypy src
```

## Configuration

Copy `.env.example` to `.env`. Defaults bind only to loopback and use local SQLite. Do not put credentials in source control. Local-only mode is the default; no cloud fallback is implemented in this foundation.

## Capability status

| Capability | Status |
|---|---|
| Standalone project directory and documented boundaries | Scaffolded |
| Typed configuration and health API | Initial slice |
| Deterministic task API and durable task state | Planned |
| Repository indexing and coding workflow | Planned |
| Ollama / vLLM / llama.cpp model gateway | Planned |
| MCP host, server manager and mock server | Planned |
| Approval and policy engine | Planned |
| Web UI / CLI / VS Code extension | Planned |
| Docker and native execution backends | Planned |
| Evaluation suite and release gates | Planned |

## Security and release policy

See [docs/SECURITY.md](docs/SECURITY.md) and [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md). No hosted CI is enabled by this project. Local quality-gate commands are documented for developers.

## License

The software license will follow the repository's MIT license. Third-party dependencies retain their own licenses; review and record them before release.
