# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""This machine's corpus index, brought to a release from a dump file (#1608).

The index is replaced atomically and only when it fits on disk, so a refused or
interrupted install leaves the corpus it held.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.infrastructure.engine.repositories.interfaces.local_dump_corpus_interface import (
    LocalDumpCorpusInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.sqlite_corpus_index_interface import (
    SqliteCorpusIndexInterface,
)


class LocalDumpCorpus(LocalDumpCorpusInterface):
    """Declared by `LocalDumpCorpusInterface`."""

    def __init__(self, index: SqliteCorpusIndexInterface, dump: Path) -> None:
        self._index = index
        self._dump = dump

    async def installed(self, corpus: str) -> DumpRelease | None:
        return await asyncio.to_thread(self._index.release, corpus)

    async def install(self, release: DumpRelease) -> None:
        await asyncio.to_thread(
            self._index.build,
            self._dump,
            source=CorpusSource(release.corpus),
            dump_date=release.dumped_on.isoformat(),
        )

    async def size_bytes(self, corpus: str) -> int:
        return self._index.size_bytes()
