# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dump file a person has put on this machine, announced as a release (#1608, ADR-0141).

vibey downloads nothing, so "a newer dump" is a newer file the person fetched.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.infrastructure.engine.repositories.sqlite_corpus_index import SqliteCorpusIndex
from vibey.infrastructure.engine.services.interfaces.local_dump_source_interface import (
    LocalDumpSourceInterface,
)


class LocalDumpSource(LocalDumpSourceInterface):
    """Declared by `LocalDumpSourceInterface`."""

    def __init__(self, dump: Path, dumped_on: date) -> None:
        self._dump = dump
        self._dumped_on = dumped_on

    @property
    def corpus(self) -> str:
        return CorpusSource.WIKIPEDIA.value

    async def latest(self) -> DumpRelease:
        digest = await asyncio.to_thread(SqliteCorpusIndex.digest, self._dump)
        return DumpRelease(self.corpus, self._dumped_on, digest)
