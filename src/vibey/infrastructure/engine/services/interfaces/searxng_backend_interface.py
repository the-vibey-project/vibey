# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SearxngBackend` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.search_hit import SearchHit


@runtime_checkable
class SearxngBackendInterface(Protocol):
    def search(self, query: str, limit: int) -> list[SearchHit]: ...

    def health(self) -> str | None:
        """None when a SearXNG (the expected one, when one is expected) answers here, else why not. Always asked afresh, for `vibey doctor`; it never raises."""
        ...

    @staticmethod
    def is_impostor(reason: str) -> bool:
        """Whether `reason` says something answered that is not (our) SearXNG."""
        ...
