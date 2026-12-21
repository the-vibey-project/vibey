# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import http.client
import urllib.request
from typing import Protocol, runtime_checkable


@runtime_checkable
class TrackedHandlerInterface(Protocol):
    """`urllib`'s http and https handler, opening each connection through its opener's
    `connection`, so the opener knows which thread opened it."""

    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        """Open `req` over plain http."""
        ...

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        """Open `req` over TLS."""
        ...
