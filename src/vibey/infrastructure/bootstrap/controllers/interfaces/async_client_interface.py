# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AsyncClient` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AsyncClientInterface(Protocol):
    @staticmethod
    def build_async_client(**kwargs: Any) -> Any:
        """Return an ``httpx.AsyncClient`` with sane defaults."""
        ...

    @staticmethod
    async def async_request_with_retry(
        method: str,
        url: str,
        *,
        client: Any | None = ...,
        headers: dict[str, str] | None = ...,
        allow_private: bool = ...,
        client_builder: Callable[[], Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Async HTTP request with traceparent and SSRF guard."""
        ...
