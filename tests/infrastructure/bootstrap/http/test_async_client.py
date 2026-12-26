# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Async HTTP client tests."""

from __future__ import annotations

import pytest

pytest.importorskip("httpx")

from vibey.infrastructure.bootstrap.controllers.async_client import AsyncClient


class _Response:
    status_code = 200


class _Client:
    def __init__(self) -> None:
        self.requests: list[tuple[str, str]] = []

    async def request(self, method: str, url: str, **kwargs: object) -> _Response:
        self.requests.append((method, url))
        return _Response()


@pytest.mark.asyncio
async def test_async_request_with_retry() -> None:
    client = _Client()
    # A literal public address: the SSRF guard judges it without a name lookup.
    resp = await AsyncClient.async_request_with_retry("GET", "https://93.184.216.34", client=client)
    assert resp.status_code == 200
    assert client.requests == [("GET", "https://93.184.216.34")]


def test_build_async_client() -> None:
    client = AsyncClient.build_async_client()
    assert client is not None
