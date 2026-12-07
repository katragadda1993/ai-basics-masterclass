import unittest
from unittest.mock import patch

import httpx

from app.provider import ModelProviderError, OpenAICompatibleLocalProvider


class BrokenResponse:
    def raise_for_status(self):
        raise httpx.ConnectError("connection failed: https://local.example/path?token=DO_NOT_LEAK")


class BrokenClient:
    instances = []

    def __init__(self, *args, **kwargs):
        self.instances.append(kwargs)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, *args, **kwargs):
        return BrokenResponse()

    async def post(self, *args, **kwargs):
        return BrokenResponse()


class ProviderErrorRedactionTests(unittest.IsolatedAsyncioTestCase):
    async def test_model_listing_error_does_not_echo_url_or_query(self):
        provider = OpenAICompatibleLocalProvider()
        with patch("app.provider.httpx.AsyncClient", BrokenClient):
            with self.assertRaises(ModelProviderError) as caught:
                await provider.list_models()
        self.assertNotIn("DO_NOT_LEAK", str(caught.exception))
        self.assertNotIn("local.example", str(caught.exception))
        self.assertFalse(BrokenClient.instances[-1].get("trust_env", True))
        self.assertFalse(BrokenClient.instances[-1].get("trust_env", True))

    async def test_chat_transport_error_does_not_echo_url_or_query(self):
        provider = OpenAICompatibleLocalProvider()
        with patch("app.provider.httpx.AsyncClient", BrokenClient):
            with self.assertRaises(ModelProviderError) as caught:
                await provider.chat([{"role": "user", "content": "hello"}], [])
        self.assertNotIn("DO_NOT_LEAK", str(caught.exception))
        self.assertNotIn("local.example", str(caught.exception))
