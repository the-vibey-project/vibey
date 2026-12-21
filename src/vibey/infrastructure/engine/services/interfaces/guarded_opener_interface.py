# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import http.client
import threading
import urllib.request
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GuardedOpenerInterface(Protocol):
    """Opens one search backend's requests: same-origin redirects only, and no proxy between
    vibey and a loopback SearXNG."""

    direct: bool
    "Whether requests skip the environment's proxy (the backend is on loopback)."

    def __call__(self, request: urllib.request.Request, timeout: float) -> Any:
        """The response, as `urllib.request.urlopen` returns it."""
        ...

    def abort(self, thread: threading.Thread) -> None:
        """Shut down the sockets the connections made in `thread` connected."""
        ...

    def connection(
        self, kind: type[http.client.HTTPConnection]
    ) -> Callable[..., http.client.HTTPConnection]:
        """A maker of `kind` connections whose `connect` records the socket it connected under
        the thread making the connection."""
        ...

    def threads(self) -> frozenset[threading.Thread]:
        """The threads, still running, whose sockets are recorded."""
        ...
