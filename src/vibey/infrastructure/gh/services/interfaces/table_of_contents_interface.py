# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.book_chapter import BookChapter


@runtime_checkable
class TableOfContentsInterface(Protocol):
    """The chapters grouped the way the nav groups them."""

    def ordered_list(self, link: Callable[[BookChapter], str]) -> str:
        """Nested <ol>s: each section a <span> heading over the list of what it holds.

        `link` turns a chapter into the href its entry points at, so one table serves
        both the EPUB navigation document and the print interior.
        """
