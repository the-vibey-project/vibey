# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Resolve a host name, in the stdlib's shape."""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AddressResolverInterface(Protocol):
    def getaddrinfo(self, host: str, port: int, *, type: int) -> list[tuple[Any, ...]]:
        """As `socket.getaddrinfo`: `OSError` when the name does not resolve."""
        ...
