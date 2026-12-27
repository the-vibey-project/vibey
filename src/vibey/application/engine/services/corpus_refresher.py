# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.application.engine.services.interfaces.corpus_refresher_interface import (
    CorpusRefresherInterface,
)
from vibey.domain.engine.models.corpus_refresh import CorpusRefresh
from vibey.domain.engine.models.stale_dump_error import StaleDumpError

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.corpus_interface import CorpusInterface
    from vibey.application.engine.services.interfaces.corpus_refresh_record_interface import (
        CorpusRefreshRecordInterface,
    )
    from vibey.application.engine.services.interfaces.dump_source_interface import (
        DumpSourceInterface,
    )


class CorpusRefresher(CorpusRefresherInterface):
    """Updates one corpus from a newer dump and records the change (#1608).

    The corpus and the record are asked separately, so each half is done only when it is
    missing: a run with nothing new does nothing, and a run that died between installing
    and recording records on replay. A dump that is not newer than what either one holds
    is refused. Which source, which corpus and when to run are the caller's.
    """

    def __init__(
        self,
        source: DumpSourceInterface,
        corpus: CorpusInterface,
        record: CorpusRefreshRecordInterface,
    ) -> None:
        self._source = source
        self._corpus = corpus
        self._record = record

    async def refresh(self) -> CorpusRefresh:
        release = await self._source.latest()
        installed = await self._corpus.installed(release.corpus)
        recorded = await self._record.latest(release.corpus)
        for held in (installed, recorded):
            if held is not None and held != release and release.dumped_on <= held.dumped_on:
                raise StaleDumpError(release, held)
        install = installed != release
        record = recorded != release
        if install:
            await self._corpus.install(release)
        # Recorded only after the corpus holds it: the ledger never claims more.
        if record:
            await self._record.record(release, recorded)
        return CorpusRefresh(release, recorded, installed=install, recorded=record)
