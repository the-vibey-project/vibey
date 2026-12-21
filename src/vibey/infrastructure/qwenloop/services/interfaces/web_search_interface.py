# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Interface for web search and fetch tools."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WebSearchInterface(Protocol):
    """Protocol for web search operations."""

    async def search(self, query: str, limit: int = ...) -> dict[str, object]:
        """Perform a web search for `query` up to `limit` results."""
        ...

    async def fetch(self, url: str) -> dict[str, object]:
        """Fetch the text content of `url`."""
        ...
