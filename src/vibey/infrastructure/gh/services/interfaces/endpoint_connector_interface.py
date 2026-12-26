# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class EndpointConnectorInterface(Protocol):
    """Attempts one endpoint once and says how long the answer took (#134; 9.b)."""

    def attempt(self, endpoint: str, *, timeout_s: float) -> float | None:
        """Seconds one attempt at `endpoint` took to be answered, or `None` when it was
        lost or is not an endpoint at all. Never raises."""
        ...
