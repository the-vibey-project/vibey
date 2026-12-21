# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.docx_interface import DocxInterface


@runtime_checkable
class DocxWriterInterface(Protocol):
    """Builds a small, portable Word document from semantic document blocks."""

    def build(
        self,
        *,
        title: str,
        author: str,
        blocks: Sequence[DocxInterface.DocxBlock],
        page_width_twips: int = ...,
        page_height_twips: int = ...,
    ) -> bytes:
        """Return an OOXML package without requiring python-docx at runtime."""

    def write(
        self,
        path: Path,
        *,
        title: str,
        author: str,
        blocks: Sequence[DocxInterface.DocxBlock],
        page_width_twips: int = ...,
        page_height_twips: int = ...,
    ) -> None:
        """Write the OOXML package to ``path``."""
