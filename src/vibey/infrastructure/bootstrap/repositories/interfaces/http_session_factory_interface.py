# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Builds the HTTP session the log shippers post through."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HttpSessionFactoryInterface(Protocol):
    def create(self) -> Any:
        """A session with `post` and `close`. An `ImportError` means `requests` is absent."""
        ...
