# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The opener every stdlib HTTP adapter is declared over."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import urllib.request

    from vibey.infrastructure.engine.services.interfaces.http_response_interface import (
        HttpResponseInterface,
    )


@runtime_checkable
class UrlOpenerInterface(Protocol):
    def __call__(
        self, request: urllib.request.Request, /, *, timeout: float | None = None
    ) -> HttpResponseInterface:
        """`urllib.request.urlopen` satisfies it.

        A status of 400 or more raises `urllib.error.HTTPError`; no answer at all raises
        `urllib.error.URLError`.
        """
        ...
