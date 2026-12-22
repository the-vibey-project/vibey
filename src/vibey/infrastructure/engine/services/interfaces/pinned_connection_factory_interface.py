# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An HTTP connection that dials a chosen address while still naming the host."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import http.client


@runtime_checkable
class PinnedConnectionFactoryInterface(Protocol):
    def connection(
        self, scheme: str, host: str, port: int, ip: str, timeout: float
    ) -> http.client.HTTPConnection: ...
