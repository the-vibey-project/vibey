# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.book_chapter import BookChapter


@runtime_checkable
class NavReaderInterface(Protocol):
    """Reads the ordered chapter list, section headings included, out of a site's nav."""

    def read(self, config_text: str) -> Sequence[BookChapter]:
        """Every chapter in nav order. Raises when the nav names none."""
