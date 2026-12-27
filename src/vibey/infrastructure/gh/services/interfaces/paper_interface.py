# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Paper` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models._doc import _Doc
    from vibey.infrastructure.gh.models.figure import Figure
    from vibey.infrastructure.gh.services.interfaces.docx_writer_interface import (
        DocxWriterInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.paper_figure_interface import (
        PaperFigureInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.paper_provenance_interface import (
        PaperProvenanceInterface,
    )


@runtime_checkable
class PaperInterface(Protocol):
    @staticmethod
    def provenance_markdown(provenance: PaperProvenanceInterface) -> str:
        """The provenance paragraph in the paper's own Markdown, so every renderer sees it."""
        ...

    @staticmethod
    def convert(markdown: str) -> _Doc:
        """The constrained conversion: headings, prose, lists, tables, code, math, refs."""
        ...

    @staticmethod
    def render_paper(
        markdown: str,
        author: str,
        journal: bool = ...,
        keywords: str = ...,
        *,
        provenance: PaperProvenanceInterface | None = ...,
    ) -> str:
        """The full IEEEtran document for docs/paper.md."""
        ...

    @staticmethod
    def figures(markdown: str) -> list[Figure]:
        """Every ```latex fence that is a figure environment, in the order the paper shows it."""
        ...

    @staticmethod
    def figure_document(figure: PaperFigureInterface) -> str:
        """A standalone LaTeX document rendering one figure at the size the paper prints it."""
        ...

    @staticmethod
    def inline_figures(markdown: str, svg: Mapping[str, str]) -> str:
        """The paper's Markdown with each rendered figure inlined for the site and the book."""
        ...

    @staticmethod
    def render_docx(
        markdown: str,
        author: str,
        journal: bool = ...,
        keywords: str = ...,
        *,
        writer: DocxWriterInterface | None = ...,
        provenance: PaperProvenanceInterface | None = ...,
    ) -> bytes:
        """Return a Word version of the paper using the same Markdown source as the PDF."""
        ...

    @staticmethod
    def write_docx(
        markdown: str,
        path: Path,
        author: str,
        journal: bool = ...,
        keywords: str = ...,
        *,
        writer: DocxWriterInterface | None = ...,
        provenance: PaperProvenanceInterface | None = ...,
    ) -> None:
        """Write the paper's DOCX form through an injectable writer."""
        ...
