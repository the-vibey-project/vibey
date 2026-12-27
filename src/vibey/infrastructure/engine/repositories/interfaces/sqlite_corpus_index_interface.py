# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.corpus_packet_source_interface import (
    CorpusPacketSourceInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.models.corpus_source import CorpusSource


@runtime_checkable
class SqliteCorpusIndexInterface(CorpusPacketSourceInterface, Protocol):
    def build(self, dump: Path, *, source: CorpusSource, dump_date: str) -> int: ...
