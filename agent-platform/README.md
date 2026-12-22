# Local Agent Platform — security core

This folder contains the standalone product implementation. The current deliverable is an **early MCP security-core slice**, not a complete installable application.

[Existing implementation and security documentation continues unchanged.]

## Task-scoped MCP tool selection (2026-12-22)

The host now provides `agent_platform.mcp.tool_selection.select_task_tools` to build a deterministic, explicit per-task tool context. The application supplies the allowlist; the helper rejects empty, duplicate, unknown, and over-limit selections, sorts selected tools deterministically, and returns detached definitions. Default limit: 12 tools (maximum configurable to 64).

This reduces accidental prompt-context expansion without trusting the model to decide what it is authorized to access. It is **not** an authorization mechanism: every call must still pass through MCPInvocationGate, with operator authentication, exact grants, schema validation, write approval and durable audit. MCP descriptions and schemas remain untrusted. See [task-scoped tool selection](docs/MCP_TASK_SCOPED_TOOLS.md).

Focused tests: `pytest -q tests/test_mcp_tool_selection.py`. They are committed but have not been executed in the GitHub connector environment.
