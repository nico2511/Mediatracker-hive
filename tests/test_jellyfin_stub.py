"""Garde réseau et surface du stub Jellyfin."""

from __future__ import annotations

import httpx
import pytest
from tests.jellyfin_stub import StubJellyfinClient, reject_jellyfin_local_url


def test_stub_unknown_attribute_raises_clear_error():
    client = StubJellyfinClient("http://example", "key", "user-1")
    with pytest.raises(AttributeError, match="no_such_api"):
        client.no_such_api()  # type: ignore[attr-defined]


def test_reject_jellyfin_local_url_message():
    with pytest.raises(AssertionError, match="jellyfin.local"):
        reject_jellyfin_local_url("http://jellyfin.local:8096/System/Info")


def test_httpx_client_blocks_jellyfin_local_request():
    with pytest.raises(AssertionError, match="jellyfin.local"):
        with httpx.Client() as http:
            http.request("GET", "http://jellyfin.local:8096/System/Info")


def test_httpx_client_blocks_jellyfin_local_send():
    request = httpx.Request("GET", "http://jellyfin.local:8096/System/Info")
    with pytest.raises(AssertionError, match="jellyfin.local"):
        with httpx.Client() as http:
            http.send(request)


@pytest.mark.anyio
async def test_httpx_async_client_blocks_jellyfin_local():
    async with httpx.AsyncClient() as http:
        with pytest.raises(AssertionError, match="jellyfin.local"):
            await http.request("GET", "http://jellyfin.local:8096/System/Info")
        with pytest.raises(AssertionError, match="jellyfin.local"):
            await http.send(httpx.Request("GET", "http://jellyfin.local:8096/ping"))
