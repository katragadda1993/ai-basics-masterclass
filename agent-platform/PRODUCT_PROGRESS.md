# Product implementation progress

Branch: `agent-platform/local-first-mvp`

## Current release

- [x] Local-first FastAPI application and browser UI
- [x] Ollama/OpenAI-compatible model adapter
- [x] Workspace-scoped list/read/search tools
- [x] Workspace research and document drafting workflows
- [x] SQLite task/event history and Markdown artifacts
- [x] Docker Compose and native Python launch paths
- [x] Live task progress via Server-Sent Events
- [x] Durable queue, bounded retry, cooperative cancellation and startup recovery
- [x] Offline demo checkpoint claims and recovery
- [x] Manual standard-library end-to-end smoke script for the offline demo path
- [x] Setup, API, troubleshooting, safety boundaries and manual verification instructions
- [ ] Dependency lockfile and broader installation reproducibility
- [ ] External evidence-backed research with citation validation
- [ ] Sandboxed software engineering workflow and review
- [ ] Approval gates and settings/credential management
- [ ] Browser and data-analysis workflows

## Latest security hardening

- [x] Validate model-produced tool calls against a strict tool-name allowlist, JSON-object requirement, exact argument fields, bounded strings and integer limits before dispatch.
- [x] Exclude symbolic links from workspace file enumeration; direct reads still resolve paths and reject targets outside the workspace.
- [x] Added regression tests for unknown tools, malformed argument types, extra fields, boolean-as-integer limits, oversized search strings and external symlink escape.
- [x] Reject malformed model tool-call JSON and non-object decoded values; never coerce malformed payloads to `{}` and accidentally invoke a default operation.
- [x] Added focused parser tests for malformed JSON, arrays, scalars, missing arguments and valid objects.
- [x] Contain unexpected adapter exceptions at the tool boundary; do not expose local exception details or filesystem paths back to the model.

## Design checks considered this session

1. Fresh install / first-run: demo path must run without model downloads or external credentials; smoke script exercises this vertical slice.
2. Restart/recovery: persisted task and step state are checked via API; existing demo checkpoints remain the deterministic recovery mechanism.
3. Untrusted workspace: smoke script uses only a controlled demo request and does not grant tools or write access to workspace content.

Alternatives: API-only unit tests are fast but do not prove routing/artifact download; a full browser-driven E2E suite adds dependencies before the UI is stable. The standard-library HTTP smoke script is a low-friction middle ground. It is not a substitute for target-machine Docker/model verification.

## Verification discipline

No test suite or runtime smoke test was executed from this session because the repository is accessible through GitHub but no runnable local checkout/container was available. The new script is committed for a manual run. Do not label a feature complete until its success and failure paths are exercised. There are deliberately no GitHub Actions CI workflows or required CI checks.

## Latest scheduled maintenance

- [x] Corrected a literal escaped newline in the dashboard script that made the final JavaScript statement syntactically invalid. Verified the committed file now contains a real line break between the cancel handler and refresh-button binding.
- [ ] Browser execution and UI smoke verification remain pending; GitHub file inspection is not a substitute for running the dashboard.
