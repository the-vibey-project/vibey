# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for one web search backend (SearXNG, Brave)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.search_hit import SearchHit


@runtime_checkable
class SearchBackendInterface(Protocol):
    """Answers one query with up to `limit` hits, or raises `WebSearchError`."""

    name: str

    def search(self, query: str, limit: int) -> list[SearchHit]:
        """The hits for `query`, best first."""
        ...
