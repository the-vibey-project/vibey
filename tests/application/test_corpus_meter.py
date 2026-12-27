# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""#1611: corpus size, refresh duration and packet latency are measured and published."""

import asyncio
from datetime import date

import pytest

from tests.application.test_corpus_refresher import OLD, Clock, Rig
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.measurement import InMemoryFleetLedgerProject, InMemoryMeasurements
from vibey.application.engine.services.corpus_meter import CorpusMeter
from vibey.application.engine.services.interfaces.corpus_meter_interface import (
    CorpusMeterInterface,
)
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.stale_dump_error import StaleDumpError
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.services.ledger_measurement_sink import LedgerMeasurementSink


def _seen(measured: InMemoryMeasurements) -> list[tuple[str, str, dict[str, float]]]:
    return [
        (m.subject.name, str(m.outcome), {str(r.metric): r.value for r in m.readings})
        for m in measured.recorded
    ]


async def test_a_refresh_and_a_check_are_measured_with_the_corpus_size() -> None:
    rig = Rig()

    await rig.refresher.refresh()
    await rig.refresher.refresh()

    assert _seen(rig.measured) == [
        ("test-corpus:refresh", "ok", {"latency_seconds": 1.0, "size_bytes": 1000.0}),
        ("test-corpus:check", "ok", {"latency_seconds": 1.0, "size_bytes": 1000.0}),
    ]
    assert {m.subject.kind for m in rig.measured.recorded} == {SubjectKind.CORPUS}


async def test_a_refused_refresh_is_measured_as_failed() -> None:
    rig = Rig()
    await rig.refresher.refresh()
    rig.source.release = DumpRelease("test-corpus", date(2020, 1, 1), "sha256:older")

    with pytest.raises(StaleDumpError):
        await rig.refresher.refresh()

    assert _seen(rig.measured)[-1] == ("test-corpus:refresh", "failed", {"latency_seconds": 1.0})


async def test_a_cancelled_refresh_is_measured_as_cancelled() -> None:
    rig = Rig()

    async def cancelled(release: DumpRelease) -> None:
        raise asyncio.CancelledError

    rig.corpus.install = cancelled  # type: ignore[method-assign]

    with pytest.raises(asyncio.CancelledError):
        await rig.refresher.refresh()

    assert _seen(rig.measured) == [("test-corpus:refresh", "cancelled", {"latency_seconds": 1.0})]


@pytest.mark.parametrize(
    ("raised", "outcome"),
    [
        (None, MeasuredOutcome.OK),
        (RuntimeError(), MeasuredOutcome.FAILED),
        (asyncio.CancelledError(), MeasuredOutcome.CANCELLED),
    ],
)
async def test_packet_latency_is_measured_however_the_compile_ends(
    raised: BaseException | None, outcome: MeasuredOutcome
) -> None:
    measured = InMemoryMeasurements()
    meter = CorpusMeter(measured, Clock())

    async def compile_packet() -> str:
        if raised is not None:
            raise raised
        return "packet"

    if raised is None:
        assert await meter.packet("test-corpus", compile_packet) == "packet"
    else:
        with pytest.raises(type(raised)):
            await meter.packet("test-corpus", compile_packet)

    assert _seen(measured) == [("test-corpus:packet", str(outcome), {"latency_seconds": 1.0})]


async def test_the_measurement_reaches_the_fleet_ledger_and_is_published() -> None:
    ledger = InMemoryLedgerRepository(projects=None)
    meter = CorpusMeter(LedgerMeasurementSink(ledger, InMemoryFleetLedgerProject()), Clock())

    await meter.record(OLD.corpus, "refresh", MeasuredOutcome.OK, meter.now(), size_bytes=2048)

    (published,) = PublicationPolicy.default_policy().apply(ledger.events).records
    assert published.payload["subject"] == {"kind": "corpus", "name": "test-corpus:refresh"}
    assert published.payload["readings"] == {
        str(Metric.LATENCY_SECONDS): 1.0,
        str(Metric.SIZE_BYTES): 2048.0,
    }


def test_the_meter_satisfies_its_interface() -> None:
    assert isinstance(Rig().meter, CorpusMeterInterface)
