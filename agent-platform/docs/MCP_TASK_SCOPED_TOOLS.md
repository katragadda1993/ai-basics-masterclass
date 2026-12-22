# Task-scoped MCP tool selection

The select_task_tools(catalog, server_id, allowed_tool_names) helper returns detached tool definitions for an explicit task allowlist, in stable name order. It rejects empty, duplicate, unknown, and over-limit selections. The default maximum is 12 tools (configurable up to 64).

The allowlist must be computed by trusted application logic using task intent and operator grants. Never ask the model to select from every connected server and then treat its selection as authorization. This helper only limits prompt context: every invocation must still pass through MCPInvocationGate, which independently validates arguments, authentication, grants, approval tickets, and audit requirements.

Tool names, descriptions, schemas, and outputs originate from external servers and remain untrusted. A selected schema is not permission to call it. Do not place secrets in descriptions or prompts. The selection limit is a count bound, not a token-budget guarantee; hosts should additionally budget serialized schema bytes.
