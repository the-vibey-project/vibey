# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The job queue is sampled per state, through the ORM seam (#658)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.dialects import postgresql

from tests.fakes.orm import FakeOrm, FakeResult
from tests.fakes.system import FakeClock
from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.engine.repositories.interfaces.job_queue_sampler_interface import (
    JobQueueSamplerInterface,
)
from vibey.infrastructure.engine.repositories.job_queue_sampler import JobQueueSampler

_NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _values(measurement: Measurement) -> dict[Metric, float]:
    return {reading.metric: reading.value for reading in measurement.readings}


def _backlog() -> FakeResult:
    ago = timedelta
    return FakeResult(
        [
            {
                "state": "ready",
                "depth": 2,
                "oldest": _NOW - ago(seconds=30),
                "due": _NOW - ago(seconds=10),
            },
            {"state": "leased", "depth": 1, "oldest": _NOW - ago(seconds=5), "due": _NOW},
        ]
    )


async def test_backlog_is_measured_per_state_and_zero_filled() -> None:
    sampler = JobQueueSampler(FakeOrm(_backlog()), clock=FakeClock(_NOW))

    found = await sampler.collect()

    assert [m.subject.name for m in found] == [
        f"postgres.job.{state.value}" for state in JobQueueSampler.BACKLOG_STATES
    ]
    assert {m.subject.kind for m in found} == {SubjectKind.QUEUE}
    assert {m.outcome for m in found} == {MeasuredOutcome.SAMPLED}
    assert [_values(m) for m in found] == [
        {Metric.DEPTH: 2, Metric.OLDEST_AGE_SECONDS: 30, Metric.WAIT_SECONDS: 10},
        {Metric.DEPTH: 1, Metric.OLDEST_AGE_SECONDS: 5},
        {Metric.DEPTH: 0},
        {Metric.DEPTH: 0},
    ]


async def test_a_ready_backlog_with_nothing_due_has_no_wait() -> None:
    rows = FakeResult([{"state": "ready", "depth": 1, "oldest": _NOW, "due": None}])
    sampler = JobQueueSampler(FakeOrm(rows), clock=FakeClock(_NOW), states=(JobState.READY,))

    (ready,) = await sampler.collect()

    assert Metric.WAIT_SECONDS not in _values(ready)


async def test_throughput_needs_a_previous_sample() -> None:
    orm = FakeOrm(FakeResult(), FakeResult(), FakeResult(scalar=6))
    clock = FakeClock(_NOW)
    sampler = JobQueueSampler(orm, clock=clock)

    first = await sampler.collect()
    clock.advance(timedelta(seconds=60))
    second = await sampler.collect()
    third = await sampler.collect()

    assert len(first) == len(third) == 4
    settled = second[-1]
    assert settled.subject.name == "postgres.job.settled"
    assert (settled.started_at, settled.ended_at) == (_NOW, _NOW + timedelta(seconds=60))
    assert _values(settled) == {Metric.COUNT: 6, Metric.THROUGHPUT_PER_SECOND: 0.1}


async def test_the_backlog_statement_filters_and_groups() -> None:
    orm = FakeOrm()

    await JobQueueSampler(orm, clock=FakeClock(_NOW)).collect()

    (statement,) = orm.connection.statements
    text = str(statement.compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]
    assert "FILTER (WHERE" in text
    assert "GROUP BY job.state" in text


def test_the_sampler_satisfies_its_interfaces() -> None:
    sampler = JobQueueSampler(FakeOrm(), clock=FakeClock(_NOW))

    assert sampler.name == "postgres.job"
    assert isinstance(sampler, MeasurementSourceInterface)
    assert isinstance(sampler, JobQueueSamplerInterface)
