# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""DESIGN research's shadow read of the local corpus, with the network refused (ADR-0141)."""

import socket
import sys
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from tests.application.fakes import make_job
from tests.fakes.design import ScriptedResearchProvider
from tests.fakes.encyclopaedia import FakeCorpusSource, MiniDump
from tests.fakes.ledger import LedgerViews
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryMeasurements
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.park import Park
from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.application.engine.services.corpus_shadow_recorder import CorpusShadowRecorder
from vibey.application.engine.services.design_research_handler import DesignResearchHandler
from vibey.domain.engine.models.corpus_config import CorpusConfig
from vibey.domain.engine.models.corpus_mode import CorpusMode
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.sovereign_research_unavailable import SovereignResearchUnavailable
from vibey.infrastructure.engine.repositories.sqlite_corpus_index import SqliteCorpusIndex


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 12, 27, tzinfo=UTC)


class Network:
    """Every way out, refused while `closed`. An audit hook cannot be removed, so it is
    switched off again instead."""

    closed = False

    def watch(self, event: str, args: tuple[object, ...]) -> None:
        if Network.closed and event in ("socket.connect", "socket.getaddrinfo"):
            raise AssertionError(f"the network was used: {event}")


sys.addaudithook(Network().watch)


@pytest.fixture
def offline() -> Iterator[None]:
    Network.closed = True
    yield
    Network.closed = False


def _job(topic: str) -> JobRecord:
    return replace(make_job(uuid4()), kind="design.research", payload={"topic": topic})


async def test_offline_research_records_a_cited_packet_and_feeds_it_to_nothing(
    tmp_path: Path, offline: None
) -> None:
    index = SqliteCorpusIndex(tmp_path / "wiki.sqlite3")
    index.build(MiniDump().write(tmp_path), source=CorpusSource.WIKIPEDIA, dump_date="2026-12-01")
    repository = InMemoryLedgerRepository(None)
    design = LedgerViews.design(repository)
    job = _job("prior-art")
    await design.append(
        job.project_id,
        job.cycle,
        None,
        None,
        DesignEvent(
            kind=EventKind.TRANSCRIPT_RECORDED,
            provenance=Provenance.UNTRUSTED,
            produced_at=FixedClock().now(),
            payload={"text": "Add the OAuth device flow"},
        ),
    )
    with pytest.raises(AssertionError, match="the network was used"):
        socket.getaddrinfo("wikipedia.org", 443)
    handler = DesignResearchHandler(
        ledger=design,
        researcher=ScriptedResearchProvider(
            fail_with=SovereignResearchUnavailable("prior-art", "offline.", evidence_name=None)
        ),
        clock=FixedClock(),
        engine_id=None,
        corpus_shadow=CorpusShadowRecorder(
            ledger=design,
            source=index,
            clock=FixedClock(),
            config=CorpusConfig(mode=CorpusMode.SHADOW),
        ),
    )

    outcome = await handler.handle(job)

    # Shadow mode changes no outcome: with no evidence the job still parks.
    assert isinstance(outcome, Park)
    recorded = repository.events[-1]
    assert recorded.payload["artifact_type"] == "vibey_corpus_context_packet"
    assert (recorded.payload["mode"], recorded.payload["status"]) == ("shadow", "ok")
    assert recorded.provenance is Provenance.UNTRUSTED
    passage = recorded.payload["passages"][0]
    assert passage["title"] == "OAuth" and passage["licence"] == "CC BY-SA 4.0"
    assert passage["url"] in passage["attribution"]
    # No DESIGN handler reads it, so no prompt is built from it.
    assert [event.kind for event in await design.all_for_project(job.project_id)] == [
        EventKind.TRANSCRIPT_RECORDED
    ]


async def test_an_empty_answer_and_an_unreadable_corpus_are_recorded_and_never_raise() -> None:
    repository = InMemoryLedgerRepository(None)
    for source, status in (
        (FakeCorpusSource(), "empty"),
        (FakeCorpusSource(FileNotFoundError("no index")), "error"),
    ):
        recorder = CorpusShadowRecorder(
            ledger=LedgerViews.design(repository),
            source=source,
            clock=FixedClock(),
            config=CorpusConfig(mode=CorpusMode.SHADOW, max_passages=2, budget_chars=900),
        )

        await recorder.record(_job("libraries"), "libraries")

        assert repository.events[-1].payload["status"] == status
        assert source.queries[0][1:] == (2, 900)
    assert repository.events[-1].payload["detail"] == "no index"


async def test_a_metered_recorder_measures_the_packet_latency() -> None:
    repository = InMemoryLedgerRepository(None)
    measured = InMemoryMeasurements()
    recorder = CorpusShadowRecorder(
        ledger=LedgerViews.design(repository),
        source=FakeCorpusSource(),
        clock=FixedClock(),
        config=CorpusConfig(mode=CorpusMode.SHADOW),
        meter=CorpusMeter(measured, FixedClock()),
    )

    await recorder.record(_job("prior-art"), "prior-art")

    (measurement,) = measured.recorded
    assert measurement.subject.name == "wikipedia:packet"
