# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import http.client
import urllib.parse
import urllib.request
from typing import TYPE_CHECKING

from vibey.infrastructure.engine.controllers.interfaces.tracked_handler_interface import (
    TrackedHandlerInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.guarded_opener import GuardedOpener


class TrackedHandler(
    urllib.request.HTTPHandler, urllib.request.HTTPSHandler, TrackedHandlerInterface
):
    """Opens http and https through `GuardedOpener.connection`, in place of `urllib`'s own two
    handlers (a subclass of both, so `build_opener` adds neither default).

    Declared by `interfaces/guarded_opener_interface.py::TrackedHandlerInterface`."""

    def __init__(self, opener: GuardedOpener) -> None:
        super().__init__()
        self._opener = opener

    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(self._opener.connection(http.client.HTTPConnection), req)

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        made = self._opener.connection(http.client.HTTPSConnection)
        return self.do_open(made, req, context=getattr(self, "_context", None))
