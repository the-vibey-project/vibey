# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Fetching a page the way a public bot should."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.explorer.models.fetch_result import FetchResult


@runtime_checkable
class PoliteFetcherInterface(Protocol):
    """Identified, rate limited per host, and never past a robots.txt refusal."""

    def fetch(self, url: str) -> FetchResult:
        """What fetching `url` came to. Failures are results, never exceptions."""
        ...
