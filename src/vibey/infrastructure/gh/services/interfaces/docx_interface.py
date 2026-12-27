# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Docx` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.docx_writer_interface import (
        DocxWriterInterface,
    )


@runtime_checkable
class DocxInterface(Protocol):
    @staticmethod
    def write_docx(
        path: Path,
        *,
        title: str,
        author: str,
        blocks: Sequence[Any],
        page_width_twips: int = ...,
        page_height_twips: int = ...,
        writer: DocxWriterInterface | None = ...,
    ) -> None:
        """Write one DOCX through an injectable writer."""
        ...
