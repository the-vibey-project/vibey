# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.web_search_answer import WebSearchAnswer


@runtime_checkable
class WebSearchPortInterface(Protocol):
    """The hub process's own local-first search: SearXNG first, Brave only as its backup."""

    async def search(self, query: str, limit: int | None) -> WebSearchAnswer:
        """The answer, or `WebToolFailed` (naming the backends asked, never the query), or
        `WebToolUnavailable` when the hub's environment sets search up wrongly."""
        ...
