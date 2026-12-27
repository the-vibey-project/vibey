# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.controllers.common import Common
from vibey.infrastructure.bootstrap.controllers.interfaces.async_client_interface import (
    AsyncClientInterface,
)


class AsyncClient(AsyncClientInterface):
    """Optional httpx async HTTP client stack."""

    @staticmethod
    def build_async_client(**kwargs: Any) -> Any:
        """Return an ``httpx.AsyncClient`` with sane defaults."""
        import httpx  # type: ignore[import-untyped]

        defaults = {"timeout": httpx.Timeout(Common.DEFAULT_TIMEOUT)}
        defaults.update(kwargs)
        return httpx.AsyncClient(**defaults)  # type: ignore[arg-type]

    @staticmethod
    async def async_request_with_retry(
        method: str,
        url: str,
        *,
        client: Any | None = None,
        headers: dict[str, str] | None = None,
        allow_private: bool = False,
        client_builder: Callable[[], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Async HTTP request with traceparent and SSRF guard."""
        Common.check_ssrf(url, allow_private=allow_private)
        hdrs = Common.inject_traceparent(headers)
        owns_client = client is None
        c = client or (client_builder or AsyncClient.build_async_client)()
        try:
            return await c.request(method.upper(), url, headers=hdrs, **kwargs)
        finally:
            if owns_client:
                await c.aclose()
