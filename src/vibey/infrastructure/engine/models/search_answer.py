# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.infrastructure.engine.models.search_hit import SearchHit


@dataclass(frozen=True, slots=True)
class SearchAnswer:
    """One query's hits, and which backend answered them.

    `backend` is `searxng`, or `brave` when the local SearXNG failed and the backup answered;
    then `fallback_reason` says why (cleaned, never the query), and `notice` is the sentence said
    on standard error when this was the first query of the process to go to Brave."""

    hits: tuple[SearchHit, ...]
    backend: str
    notice: str | None = None
    fallback_reason: str | None = None
