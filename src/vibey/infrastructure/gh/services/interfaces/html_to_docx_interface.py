# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.docx_types import DocxTypes


@runtime_checkable
class HtmlToDocxInterface(Protocol):
    """Turns the sanitized HTML body of a book chapter into semantic blocks."""

    def convert(self, body: str, *, leading_title: str = ...) -> Sequence[DocxTypes.DocxBlock]:
        """Convert headings, prose, lists, code and tables without dropping content."""
