# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes of the corpus refresh ports (vibey#1608)."""

from vibey.application.engine.services.interfaces.corpus_interface import CorpusInterface
from vibey.application.engine.services.interfaces.corpus_refresh_record_interface import (
    CorpusRefreshRecordInterface,
)
from vibey.application.engine.services.interfaces.dump_source_interface import DumpSourceInterface
from vibey.domain.engine.models.dump_release import DumpRelease


class InMemoryDumpSource(DumpSourceInterface):
    """Announces whatever `release` holds now; a test moves it to publish a newer dump."""

    def __init__(self, release: DumpRelease) -> None:
        self.release = release

    @property
    def corpus(self) -> str:
        return self.release.corpus

    async def latest(self) -> DumpRelease:
        return self.release


class InMemoryCorpus(CorpusInterface):
    """Holds one release per corpus and grows by 1000 bytes with each install."""

    def __init__(self) -> None:
        self.held: dict[str, DumpRelease] = {}
        self.installs: list[DumpRelease] = []

    async def installed(self, corpus: str) -> DumpRelease | None:
        return self.held.get(corpus)

    async def install(self, release: DumpRelease) -> None:
        self.installs.append(release)
        self.held[release.corpus] = release

    async def size_bytes(self, corpus: str) -> int:
        return 1000 * sum(release.corpus == corpus for release in self.installs)


class InMemoryCorpusRefreshRecord(CorpusRefreshRecordInterface):
    def __init__(self) -> None:
        self.records: list[tuple[DumpRelease, DumpRelease | None]] = []

    async def latest(self, corpus: str) -> DumpRelease | None:
        found = [release for release, _ in self.records if release.corpus == corpus]
        return found[-1] if found else None

    async def record(self, release: DumpRelease, previous: DumpRelease | None) -> None:
        self.records.append((release, previous))
