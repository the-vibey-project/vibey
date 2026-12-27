# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import socket

from vibey.infrastructure.engine.services.interfaces.socket_connector_interface import (
    SocketConnectorInterface,
)


class SocketConnector(SocketConnectorInterface):
    """A TCP connection, as `socket.create_connection` makes it."""

    def connect(self, host: str, port: int, timeout: float) -> socket.socket:
        return socket.create_connection((host, port), timeout=timeout)
