# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Open a stream socket to a host and port."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    import socket


@runtime_checkable
class SocketConnectorInterface(Protocol):
    def connect(self, host: str, port: int, timeout: float) -> socket.socket:
        """A connected socket, or `OSError`."""
        ...
