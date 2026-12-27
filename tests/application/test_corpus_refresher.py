# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""#1608: a refresh updates the corpus from a newer dump, records it, and repeats as a no-op."""

from datetime import UTC, date, datetime, timedelta

import pytest

from tests.fakes.ledger_publication import InMemoryLedgerSearch
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryFleetLedgerProject, InMemoryMeasurements
from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.application.engine.services.corpus_refresher import CorpusRefresher
from vibey.application.engine.services.interfaces.corpus_interface import CorpusInterface
from vibey.application.engine.services.interfaces.corpus_refresher_interface import (
    CorpusRefresherInterface,
)
from vibey.application.engine.services.interfaces.dump_source_interface import DumpSourceInterface
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.stale_dump_error import StaleDumpError
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.repositories.interfaces.ledger_corpus_refresh_record_interface import (
    LedgerCorpusRefreshRecordInterface,
)
from vibey.infrastructure.engine.repositories.ledger_corpus_refresh_record import (
    LedgerCorpusRefreshRecord,
)

OLD = DumpRelease("test-corpus", date(2026, 11, 1), "sha256:old")
NEW = DumpRelease("test-corpus", date(2026, 12, 1), "sha256:new")


class Source:
    corpus = "test-corpus"

    def __init__(self, release: DumpRelease) -> None:
        self.release = release

    async def latest(self) -> DumpRelease:
        return self.release


class Corpus:
    def __init__(self) -> None:
        self.held: dict[str, DumpRelease] = {}
        self.installs: list[DumpRelease] = []

    async def size_bytes(self, corpus: str) -> int:
        return 1000 * len(self.installs)

    async def installed(self, corpus: str) -> DumpRelease | None:
        return self.held.get(corpus)

    async def install(self, release: DumpRelease) -> None:
        self.installs.append(release)
        self.held[release.corpus] = release


class Clock:
    """Moves one second on every reading."""

    def __init__(self) -> None:
        self._readings = 0

    def now(self) -> datetime:
        self._readings += 1
        return datetime(2026, 12, 2, tzinfo=UTC) + timedelta(seconds=self._readings)


class Rig:
    def __init__(self) -> None:
        self.ledger = InMemoryLedgerRepository(projects=None)
        self.source = Source(OLD)
        self.corpus = Corpus()
        self.record = LedgerCorpusRefreshRecord(
            self.ledger,
            InMemoryLedgerSearch(self.ledger),
            InMemoryFleetLedgerProject(),
            Clock(),
        )
        self.measured = InMemoryMeasurements()
        self.meter = CorpusMeter(self.measured, Clock())
        self.refresher = CorpusRefresher(self.source, self.corpus, self.record, self.meter)


async def test_a_newer_dump_is_installed_and_recorded() -> None:
    rig = Rig()
    await rig.refresher.refresh()
    rig.source.release = NEW

    done = await rig.refresher.refresh()

    assert (done.release, done.previous, done.installed, done.recorded) == (NEW, OLD, True, True)
    assert rig.corpus.installs == [OLD, NEW]
    last = rig.ledger.events[-1]
    assert last.kind is EventKind.CORPUS_REFRESHED
    assert dict(last.payload) == {
        "corpus": "test-corpus",
        "dumped_on": "2026-12-01",
        "digest": "sha256:new",
        "previous_dumped_on": "2026-11-01",
        "previous_digest": "sha256:old",
    }


async def test_running_it_again_changes_nothing() -> None:
    rig = Rig()
    await rig.refresher.refresh()

    again = await rig.refresher.refresh()

    assert (again.installed, again.recorded) == (False, False)
    assert rig.corpus.installs == [OLD]
    assert len(rig.ledger.events) == 1


async def test_a_run_that_died_before_recording_records_on_replay() -> None:
    rig = Rig()
    rig.ledger.fail_next_append(RuntimeError("died"))
    with pytest.raises(RuntimeError, match="died"):
        await rig.refresher.refresh()

    replay = await rig.refresher.refresh()

    assert (replay.installed, replay.recorded) == (False, True)
    assert rig.corpus.installs == [OLD]
    assert len(rig.ledger.events) == 1


async def test_a_corpus_that_lost_its_dump_is_reinstalled_without_a_second_record() -> None:
    rig = Rig()
    await rig.refresher.refresh()
    rig.corpus.held.clear()

    again = await rig.refresher.refresh()

    assert (again.installed, again.recorded) == (True, False)
    assert len(rig.ledger.events) == 1


@pytest.mark.parametrize(
    "offered", [OLD, DumpRelease("test-corpus", NEW.dumped_on, "sha256:other")]
)
async def test_a_dump_that_is_not_newer_is_refused(offered: DumpRelease) -> None:
    rig = Rig()
    rig.source.release = NEW
    await rig.refresher.refresh()
    rig.source.release = offered

    with pytest.raises(StaleDumpError, match="not newer") as refused:
        await rig.refresher.refresh()

    assert (refused.value.offered, refused.value.held) == (offered, NEW)
    assert rig.corpus.installs == [NEW]
    assert len(rig.ledger.events) == 1


async def test_each_corpus_reads_its_own_record() -> None:
    rig = Rig()
    await rig.refresher.refresh()

    assert await rig.record.latest("test") is None
    assert await rig.record.latest("test-corpus") == OLD


@pytest.mark.parametrize(
    ("corpus", "digest"),
    [("", "d"), ("x" * 65, "d"), ("Has Space", "d"), ('a"b', "d"), ("ok", "  ")],
)
def test_a_release_that_cannot_be_found_again_is_refused(corpus: str, digest: str) -> None:
    with pytest.raises(ValueError):
        DumpRelease(corpus, OLD.dumped_on, digest)


def test_the_event_is_withheld_from_publication() -> None:
    assert EventKind.CORPUS_REFRESHED in PublicationPolicy.WITHHELD_KINDS


def test_the_parts_satisfy_their_interfaces() -> None:
    rig = Rig()
    assert isinstance(rig.source, DumpSourceInterface)
    assert isinstance(rig.corpus, CorpusInterface)
    assert isinstance(rig.record, LedgerCorpusRefreshRecordInterface)
    assert isinstance(rig.refresher, CorpusRefresherInterface)
