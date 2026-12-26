# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What builds an Azure App Configuration client."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AppConfigurationClientFactoryInterface(Protocol):
    def create(self, *, connection_string: str, endpoint: str) -> Any:
        """A client from the connection string when there is one, else from the endpoint."""
        ...
