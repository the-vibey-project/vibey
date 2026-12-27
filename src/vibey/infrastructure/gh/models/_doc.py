# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.paper_document_interface import (
    PaperDocumentInterface,
)


@dataclass
class _Doc(PaperDocumentInterface):
    title: str = ""
    abstract: list[str] = None  # type: ignore[assignment]
    body: list[str] = None  # type: ignore[assignment]
    bibliography: list[str] = None  # type: ignore[assignment]
    tail: list[str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        self.abstract = []
        self.body = []
        self.bibliography = []
        self.tail = []
