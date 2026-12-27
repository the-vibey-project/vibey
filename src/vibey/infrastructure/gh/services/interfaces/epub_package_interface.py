# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.book_chapter import BookChapter


@runtime_checkable
class EpubPackageInterface(Protocol):
    """Writes the EPUB 3 container a reader, and KDP's ingestion, will open."""

    def identifier(self, meta: Mapping[str, str]) -> str:
        """The publication's unique identifier -- the same for the same book, every build."""

    def write(
        self,
        path: Path,
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        bodies: Mapping[str, str],
        now: datetime.datetime,
    ) -> None:
        """Write the package to `path`. `now` stamps `dcterms:modified`."""
