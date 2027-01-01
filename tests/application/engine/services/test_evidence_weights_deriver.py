# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each engine's evidence factor, derived from its measured runs and ledgered on change (8.g)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.observability import RecordingLogger
from tests.fakes.system import FakeClock
from vibey.application.engine.services.evidence_weights_deriver import EvidenceWeightsDeriver
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.evidence_config import EvidenceConfig
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_build_ledger import PostgresBuildLedger

PROJECT = uuid4()
FAST, SLOW = EngineId.CLAUDELOOP, EngineId.CODEXLOOP
START = datetime(2026, 1, 1, tzinfo=UTC)


class _Rig:
    def __init__(self, config: EvidenceConfig | None = None) -> None:
        self.ledger = InMemoryLedgerRepository((PROJECT,))
        self.logger = RecordingLogger()
        self.deriver = EvidenceWeightsDeriver(
            ledger=self.ledger,
            recorder=PostgresBuildLedger(self.ledger),
            config=config or EvidenceConfig(),
            clock=FakeClock(),
            logger=self.logger,
        )

    async def event(self, payload: dict[str, object], *, job_id: UUID | None) -> None:
        await self.ledger.append(
            LedgerEventDraft(
                project_id=PROJECT,
                cycle=2,
                phase=Phase.BUILD,
                kind=EventKind.MEASUREMENT_RECORDED,
                engine_id=None,
                job_id=job_id,
                causation_id=None,
                correlation_id=DeliveryCorrelation().for_project(PROJECT).value,
                provenance=Provenance.AGENT,
                produced_at=START,
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )

    async def runs(
        self,
        engine: EngineId,
        count: int,
        latency: float,
        outcome: MeasuredOutcome = MeasuredOutcome.OK,
        *,
        job_id: UUID | None = None,
    ) -> None:
        for _ in range(count):
            measurement = Measurement(
                measurement_id=uuid4(),
                subject=MeasuredSubject(SubjectKind.LOOP, engine.value),
                outcome=outcome,
                started_at=START,
                ended_at=START + timedelta(seconds=latency),
                readings=(Reading(Metric.LATENCY_SECONDS, latency),),
            )
            await self.event(MeasurementCodec().encode(measurement), job_id=job_id or uuid4())

    async def factors(self) -> dict[EngineId, float]:
        return dict(await self.deriver.factors(PROJECT, (FAST, SLOW)))

    async def derived(self) -> list[object]:
        events = await self.ledger.all_for_project(PROJECT)
        return [e for e in events if e.kind is EventKind.WEIGHTS_DERIVED]


async def test_factors_follow_measured_latency() -> None:
    rig, last_job = _Rig(), uuid4()
    await rig.runs(FAST, 25, 10.0)
    await rig.runs(SLOW, 24, 20.0)
    await rig.runs(SLOW, 1, 20.0, job_id=last_job)

    assert await rig.factors() == {FAST: 1.2247, SLOW: 0.866}

    (event,) = await rig.derived()
    assert (event.job_id, event.cycle, event.engine_id) == (last_job, 2, None)  # type: ignore[attr-defined]
    newest = (await rig.ledger.all_for_project(PROJECT))[-2]
    assert event.causation_id == newest.event_id  # type: ignore[attr-defined]
    assert event.payload["factors"] == {"claudeloop": 1.2247, "codexloop": 0.866}  # type: ignore[attr-defined]
    assert event.payload["evidence"]["codexloop"] == {  # type: ignore[attr-defined]
        "successes": 25,
        "failures": 0,
        "median_latency_s": 20.0,
        "samples": 25,
    }
    assert event.payload["window"] == 50  # type: ignore[attr-defined]


async def test_unchanged_factors_write_no_event() -> None:
    rig = _Rig()
    await rig.runs(FAST, 25, 10.0)
    await rig.runs(SLOW, 25, 20.0)

    assert await rig.factors() == await rig.factors()
    assert len(await rig.derived()) == 1


async def test_no_measured_run_writes_nothing() -> None:
    rig = _Rig()

    assert await rig.factors() == {FAST: 1.0, SLOW: 1.0}
    assert await rig.derived() == []


async def test_capacity_rejections_are_not_failures() -> None:
    rig = _Rig(EvidenceConfig(window=25))
    await rig.runs(FAST, 25, 10.0)
    await rig.runs(SLOW, 25, 20.0)
    # More than a whole window of them: they neither count nor push real samples out.
    await rig.runs(SLOW, 30, 1.0, MeasuredOutcome.REJECTED)
    await rig.runs(SLOW, 30, 1.0, MeasuredOutcome.CANCELLED)

    assert await rig.factors() == {FAST: 1.2247, SLOW: 0.866}


async def test_window_limits_the_samples() -> None:
    rig = _Rig(EvidenceConfig(window=5, min_samples=5))
    await rig.runs(SLOW, 10, 500.0, MeasuredOutcome.FAILED)
    await rig.runs(FAST, 5, 10.0)
    await rig.runs(SLOW, 5, 20.0)

    assert await rig.factors() == {FAST: 1.2247, SLOW: 0.866}


async def test_disabled_reads_nothing() -> None:
    class _NoReads(InMemoryLedgerRepository):
        async def all_for_project(self, project_id: UUID) -> tuple:  # type: ignore[type-arg, override]
            raise AssertionError("a disabled derivation read the ledger")

    ledger = _NoReads()
    deriver = EvidenceWeightsDeriver(
        ledger=ledger,
        recorder=PostgresBuildLedger(ledger),
        config=EvidenceConfig(enabled=False),
        clock=FakeClock(),
        logger=RecordingLogger(),
    )

    assert await deriver.factors(PROJECT, (FAST, SLOW)) == {FAST: 1.0, SLOW: 1.0}


async def test_malformed_measurement_is_skipped() -> None:
    rig = _Rig()
    await rig.event({"schema": "not-a-measurement"}, job_id=uuid4())
    await rig.runs(FAST, 25, 10.0)
    await rig.runs(SLOW, 25, 20.0)

    assert await rig.factors() == {FAST: 1.2247, SLOW: 0.866}
    assert any("evidence_weights.malformed" in str(line) for line in rig.logger.lines)


async def test_factors_that_cannot_be_published_are_not_applied() -> None:
    rig = _Rig()
    for engine, latency in ((FAST, 10.0), (SLOW, 20.0)):
        for _ in range(25):
            measurement = Measurement(
                measurement_id=uuid4(),
                subject=MeasuredSubject(SubjectKind.LOOP, engine.value),
                outcome=MeasuredOutcome.OK,
                started_at=START,
                ended_at=START,
                readings=(Reading(Metric.LATENCY_SECONDS, latency),),
            )
            await rig.event(MeasurementCodec().encode(measurement), job_id=None)

    assert await rig.factors() == {FAST: 1.0, SLOW: 1.0}
    assert await rig.derived() == []


async def test_runs_of_engines_that_were_not_asked_about_are_ignored() -> None:
    rig = _Rig()
    await rig.runs(EngineId.QWENLOOP, 25, 1.0)
    await rig.runs(FAST, 25, 10.0)
    await rig.runs(SLOW, 25, 20.0)

    assert await rig.factors() == {FAST: 1.2247, SLOW: 0.866}


async def test_an_unreadable_reading_keeps_the_run_and_is_said_once() -> None:
    """Records already stored with redacted counts: their outcome and latency still count."""
    rig = _Rig()
    stored = MeasurementCodec().encode(
        Measurement(
            measurement_id=uuid4(),
            subject=MeasuredSubject(SubjectKind.LOOP, FAST.value),
            outcome=MeasuredOutcome.OK,
            started_at=START,
            ended_at=START,
            readings=(Reading(Metric.LATENCY_SECONDS, 10.0),),
        )
    )
    stored["readings"] = {"latency_seconds": 10.0, "input_tokens": "[REDACTED]"}
    await rig.event(stored, job_id=uuid4())
    await rig.event({"schema": "not-a-measurement"}, job_id=uuid4())
    await rig.runs(FAST, 24, 10.0)
    await rig.runs(SLOW, 25, 20.0)

    assert await rig.factors() == {FAST: 1.2247, SLOW: 0.866}
    await rig.factors()

    warned = [str(line) for line in rig.logger.lines if "evidence_weights." in str(line)]
    assert sum("evidence_weights.unreadable_readings" in line for line in warned) == 1
    assert sum("evidence_weights.malformed" in line for line in warned) == 1
