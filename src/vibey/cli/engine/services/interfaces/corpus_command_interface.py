# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.corpus_source import CorpusSource


@runtime_checkable
class CorpusCommandInterface(Protocol):
    """Each method returns the exit code."""

    def build(
        self, dump: Path, *, dump_date: str, source: CorpusSource = ..., index: str = ...
    ) -> int: ...

    def refresh(self, dump: Path, *, dump_date: str, index: str = ...) -> int: ...

    def query(self, words: str, *, index: str = ...) -> int: ...
