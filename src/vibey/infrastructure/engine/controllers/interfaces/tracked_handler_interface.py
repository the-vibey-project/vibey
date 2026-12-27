# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TrackedHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

import http.client
import urllib.request
from typing import Protocol, runtime_checkable


@runtime_checkable
class TrackedHandlerInterface(Protocol):
    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse: ...

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse: ...
