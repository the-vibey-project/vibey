# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import http.client
import socket
import time
from collections.abc import Callable
from urllib.parse import urlsplit

from vibey.infrastructure.gh.models.endpoint import Endpoint
from vibey.infrastructure.gh.services.interfaces.endpoint_connector_interface import (
    EndpointConnectorInterface,
)


class EndpointConnector(EndpointConnectorInterface):
    """One attempt at one declared endpoint, timed (#134).

    `tcp://host:port` opens a TCP connection; `http://` and `https://` send a `HEAD` and
    count any HTTP status as an answer, because reachability asks whether the endpoint
    answers, not whether it approves. An attempt that fails is lost: `None`, never a raise.

    The engine context has a socket seam of its own; `gh` may not import `engine`
    (`[tool.vibey.layout.context_imports]`), so this one speaks the standard library.
    """

    def __init__(self, *, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic

    @staticmethod
    def parse(endpoint: str) -> Endpoint | None:
        """The parts of `endpoint`, or `None` when it is not one this can attempt."""
        try:
            parts = urlsplit(endpoint)
            port = parts.port
        except ValueError:
            return None
        scheme = parts.scheme.lower()
        host = parts.hostname or ""
        if scheme not in ("tcp", "http", "https") or not host:
            return None
        if port is None:
            if scheme == "tcp":
                return None
            port = 443 if scheme == "https" else 80
        if port < 1:
            return None
        path = parts.path or "/"
        if parts.query:
            path = f"{path}?{parts.query}"
        return Endpoint(scheme, host, port, path)

    def attempt(self, endpoint: str, *, timeout_s: float) -> float | None:
        target = self.parse(endpoint)
        if target is None:
            return None
        start = self._clock()
        try:
            if target.scheme == "tcp":
                with socket.create_connection((target.host, target.port), timeout=timeout_s):
                    pass
            else:
                factory: type[http.client.HTTPConnection] = (
                    http.client.HTTPSConnection
                    if target.scheme == "https"
                    else http.client.HTTPConnection
                )
                connection = factory(target.host, target.port, timeout=timeout_s)
                try:
                    connection.request("HEAD", target.path)
                    connection.getresponse().close()
                finally:
                    connection.close()
        except (OSError, ValueError, http.client.HTTPException):
            return None
        return round(max(self._clock() - start, 0.0), 6)
