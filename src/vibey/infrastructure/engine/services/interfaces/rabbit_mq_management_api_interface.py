# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RabbitMqManagementApiInterface(Protocol):
    """Authenticated requests to one broker's management API, scoped to one vhost."""

    vhost: str

    def name(self, value: str) -> str: ...

    def request(self, method: str, path: str, payload: dict[str, object] | None = ...) -> Any:
        """The decoded JSON, or None for an empty body; an HTTP error raises."""
        ...
