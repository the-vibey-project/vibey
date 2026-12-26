# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What builds an Azure Communication Services email client."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class EmailClientFactoryInterface(Protocol):
    def create(self, connection_string: str) -> Any:
        """An email client for `connection_string`."""
        ...
