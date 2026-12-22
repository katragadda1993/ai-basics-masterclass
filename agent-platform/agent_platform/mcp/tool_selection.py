"""Explicit, deterministic MCP tool selection for task-scoped model context.

Selection is an application policy decision, never a model-controlled discovery
step. Returned schemas are detached copies; descriptions remain untrusted data.
"""
from __future__ import annotations

from typing import Any

from agent_platform.mcp.catalog import CatalogCache


def select_task_tools(
    catalog: CatalogCache,
    server_id: str,
    allowed_tool_names: tuple[str, ...] | list[str],
    *,
    max_tools: int = 12,
) -> tuple[dict[str, Any], ...]:
    """Return only explicitly allowlisted tools in stable name order.

    The caller derives the allowlist from the task and operator grants. Unknown
    names, duplicates, empty selections and oversized selections fail closed.
    This helper does not grant invocation permission; MCPInvocationGate remains
    mandatory for every call.
    """
    if isinstance(max_tools, bool) or not isinstance(max_tools, int) or not 1 <= max_tools <= 64:
        raise ValueError("max_tools must be an integer in [1, 64]")
    if not isinstance(allowed_tool_names, (tuple, list)) or not allowed_tool_names:
        raise ValueError("an explicit non-empty task tool allowlist is required")
    if len(allowed_tool_names) > max_tools:
        raise ValueError("task tool selection exceeds the configured limit")
    if any(not isinstance(name, str) or not name.strip() for name in allowed_tool_names):
        raise ValueError("tool names must be non-empty strings")
    if len(set(allowed_tool_names)) != len(allowed_tool_names):
        raise ValueError("duplicate tool names are not allowed")

    available = {tool["name"]: tool for tool in catalog.get(server_id)}
    unknown = set(allowed_tool_names) - available.keys()
    if unknown:
        raise ValueError(f"unknown task tools: {', '.join(sorted(unknown))}")
    return tuple(available[name] for name in sorted(allowed_tool_names))
