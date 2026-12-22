# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import socket
from typing import Any

from vibey.infrastructure.engine.services.interfaces.address_resolver_interface import (
    AddressResolverInterface,
)


class AddressResolver(AddressResolverInterface):
    """The machine's own name resolution."""

    def getaddrinfo(self, host: str, port: int, *, type: int) -> list[tuple[Any, ...]]:
        return socket.getaddrinfo(host, port, type=type)
