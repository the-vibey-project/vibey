# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Book` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.book_chapter import BookChapter
    from vibey.infrastructure.gh.services.interfaces.chapter_sanitizer_interface import (
        ChapterSanitizerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.docx_writer_interface import (
        DocxWriterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.epub_package_interface import (
        EpubPackageInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.print_interior_interface import (
        PrintInteriorInterface,
    )


@runtime_checkable
class BookInterface(Protocol):
    @staticmethod
    def chapters_from_nav(config_text: str) -> list[BookChapter]:
        """The ordered chapter list from a site configuration's `nav:` block."""
        ...

    @staticmethod
    def extract_main(page_html: str, sanitizer: ChapterSanitizerInterface | None = ...) -> str:
        """The chapter body from a built page, as XHTML an EPUB reader will open."""
        ...

    @staticmethod
    def build_book(
        site_dir: Path,
        config_text: str,
        output_dir: Path,
        meta: dict[str, str],
        sanitizer: ChapterSanitizerInterface | None = ...,
        *,
        interior: PrintInteriorInterface | None = ...,
        package: EpubPackageInterface | None = ...,
        docx_writer: DocxWriterInterface | None = ...,
    ) -> dict[str, Path]:
        """Build book.epub, book-print.html and book.docx from a built site and its nav."""
        ...

    @staticmethod
    def build_docx_blocks(
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        bodies: Mapping[str, str],
        year: int,
    ) -> tuple[Any, ...]:
        """Build the editable book's front matter, contents and chapter blocks."""
        ...
