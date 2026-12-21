# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.book_chapter import BookChapter


@runtime_checkable
class PrintInteriorInterface(Protocol):
    """Renders the print-ready HTML a headless browser prints as the paperback interior."""

    def css(self) -> str:
        """The interior's stylesheet: trim, mirrored margins, folios and typography."""

    def render(
        self,
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        bodies: Mapping[str, str],
        year: int,
    ) -> str:
        """The whole interior as one HTML document: front matter, contents, chapters.

        `bodies` maps each chapter's slug to its extracted content.
        """
