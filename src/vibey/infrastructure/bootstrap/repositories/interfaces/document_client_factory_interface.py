# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the document database client `NoSqlHandler` inserts through."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DocumentClientFactoryInterface(Protocol):
    def create(self, uri: str, connect_timeout_ms: int) -> Any:
        """A client with `[database][collection]` and `close`. An `ImportError` means
        the driver is absent."""
        ...
