# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Async HTTP client tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytest.importorskip("httpx")

from vibey.infrastructure.bootstrap.controllers.async_client import AsyncClient


@pytest.mark.asyncio
async def test_async_request_with_retry() -> None:
    client = MagicMock()
    client.request = AsyncMock(return_value=MagicMock(status_code=200))
    with patch("vibey.infrastructure.bootstrap.controllers.common.Common.check_ssrf"):
        resp = await AsyncClient.async_request_with_retry(
            "GET", "https://example.com", client=client
        )
    assert resp.status_code == 200


def test_build_async_client() -> None:
    client = AsyncClient.build_async_client()
    assert client is not None
