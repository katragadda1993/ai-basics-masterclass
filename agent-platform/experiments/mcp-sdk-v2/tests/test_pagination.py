from __future__ import annotations

from types import SimpleNamespace

import pytest

from probe import list_all_pages


class FakeClient:
    def __init__(self, pages):
        self.pages = pages
        self.cursors = []

    async def list_tools(self, *, cursor=None):
        self.cursors.append(cursor)
        return self.pages[cursor]


@pytest.mark.asyncio
async def test_pagination_passes_opaque_cursors_verbatim():
    client = FakeClient({
        None: SimpleNamespace(tools=["a"], next_cursor="opaque:/+=="),
        "opaque:/+==": SimpleNamespace(tools=["b"], next_cursor=None),
    })
    assert await list_all_pages(client, "list_tools", "tools") == ["a", "b"]
    assert client.cursors == [None, "opaque:/+=="]


@pytest.mark.asyncio
async def test_repeated_cursor_fails_closed():
    client = FakeClient({
        None: SimpleNamespace(tools=["a"], next_cursor="cursor-1"),
        "cursor-1": SimpleNamespace(tools=["b"], next_cursor="cursor-1"),
    })
    with pytest.raises(ValueError, match="cursor repeated"):
        await list_all_pages(client, "list_tools", "tools")


@pytest.mark.asyncio
async def test_page_limit_is_enforced():
    client = FakeClient({
        None: SimpleNamespace(tools=["a"], next_cursor="next"),
        "next": SimpleNamespace(tools=["b"], next_cursor="last"),
    })
    with pytest.raises(ValueError, match="page limit"):
        await list_all_pages(client, "list_tools", "tools", max_pages=1)


@pytest.mark.asyncio
async def test_item_limit_is_enforced_before_returning_partial_catalog():
    client = FakeClient({
        None: SimpleNamespace(tools=["a", "b"], next_cursor=None),
    })
    with pytest.raises(ValueError, match="item limit"):
        await list_all_pages(client, "list_tools", "tools", max_items=1)


@pytest.mark.asyncio
async def test_malformed_page_shape_is_rejected():
    client = FakeClient({None: SimpleNamespace(tools=None, next_cursor=None)})
    with pytest.raises(ValueError, match="invalid item collection"):
        await list_all_pages(client, "list_tools", "tools")


@pytest.mark.asyncio
async def test_pagination_limits_reject_booleans():
    client = FakeClient({None: SimpleNamespace(tools=[], next_cursor=None)})
    with pytest.raises(ValueError, match="positive integers"):
        await list_all_pages(client, "list_tools", "tools", max_pages=True)
