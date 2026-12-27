# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WebSearchCmd` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class WebSearchCmdInterface(Protocol):
    @staticmethod
    def web_search_cmd(query: str = ..., run_id: str | None = ...) -> None:
        """Enable web search and inject the query as an immediate prompt."""
        ...
