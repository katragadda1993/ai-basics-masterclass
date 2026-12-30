from __future__ import annotations

import math

import pytest

from agent_platform.mcp.sdk_v2_compat import MCPV2ClientConnection


def test_arguments_accept_shared_acyclic_references():
    shared = {"value": 1}
    assert MCPV2ClientConnection._validate_arguments(
        {"left": shared, "right": shared}
    ) == {"left": {"value": 1}, "right": {"value": 1}}


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_arguments_reject_non_finite_numbers(value):
    with pytest.raises(ValueError, match="non-finite"):
        MCPV2ClientConnection._validate_arguments({"value": value})


def test_arguments_reject_non_string_object_keys():
    with pytest.raises(ValueError, match="keys must be strings"):
        MCPV2ClientConnection._validate_arguments({1: "invalid"})


def test_arguments_reject_cycles():
    cyclic = []
    cyclic.append(cyclic)
    with pytest.raises(ValueError, match="cyclic"):
        MCPV2ClientConnection._validate_arguments({"value": cyclic})


def test_arguments_reject_unsupported_python_objects():
    with pytest.raises(ValueError, match="JSON-compatible"):
        MCPV2ClientConnection._validate_arguments({"value": object()})


@pytest.mark.parametrize("timeout", [True, 0, -1, math.inf, 301])
def test_constructor_rejects_invalid_timeouts(timeout):
    with pytest.raises(ValueError, match="timeout_seconds"):
        MCPV2ClientConnection(object(), timeout_seconds=timeout)


@pytest.mark.parametrize("max_pages", [True, 0, -1, 1001])
def test_constructor_rejects_invalid_page_limits(max_pages):
    with pytest.raises(ValueError, match="max_pages"):
        MCPV2ClientConnection(object(), max_pages=max_pages)


@pytest.mark.asyncio
async def test_list_tools_rejects_repeated_pagination_cursor():
    class Page:
        def __init__(self, tools, next_cursor):
            self.tools = tools
            self.next_cursor = next_cursor

    class Client:
        async def list_tools(self, *, cursor=None):
            return Page([], "repeat")

    connection = MCPV2ClientConnection(object())
    connection._client = Client()
    with pytest.raises(RuntimeError, match="repeated a pagination cursor"):
        await connection.list_tools()


@pytest.mark.asyncio
async def test_list_tools_rejects_malformed_page():
    class Page:
        tools = None
        next_cursor = None

    class Client:
        async def list_tools(self, *, cursor=None):
            return Page()

    connection = MCPV2ClientConnection(object())
    connection._client = Client()
    with pytest.raises(RuntimeError, match="tools must be a list"):
        await connection.list_tools()


@pytest.mark.asyncio
async def test_list_tools_enforces_page_limit():
    class Page:
        tools = []
        next_cursor = "next"

    class Client:
        async def list_tools(self, *, cursor=None):
            return Page()

    connection = MCPV2ClientConnection(object(), max_pages=1)
    connection._client = Client()
    with pytest.raises(RuntimeError, match="page limit"):
        await connection.list_tools()
