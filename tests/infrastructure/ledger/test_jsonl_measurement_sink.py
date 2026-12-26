# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A process with no database records to the family's measurement log (#648)."""

from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from vibey.application.engine.services.interfaces.measurement_port_interface import (
    MeasurementPortInterface,
)
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.infrastructure.engine.services.interfaces.jsonl_measurement_sink_interface import (
    JsonlMeasurementSinkInterface,
)
from vibey.infrastructure.engine.services.jsonl_measurement_sink import JsonlMeasurementSink
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog

_NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _measurement(
    kind: SubjectKind = SubjectKind.QUEUE, scope: MeasurementScope | None = None
) -> Measurement:
    return Measurement(
        measurement_id=uuid4(),
        subject=MeasuredSubject(kind, "x"),
        outcome=MeasuredOutcome.OK,
        started_at=_NOW,
        ended_at=_NOW,
        readings=tuple(Reading(metric, 1.0) for metric in Metric),
        instance="h1",
        detail="d",
        causation_id=uuid4(),
        scope=scope,
    )


@pytest.mark.parametrize("kind", list(SubjectKind))
async def test_the_log_and_the_codec_agree_on_every_kind_and_metric(
    kind: SubjectKind, tmp_path: Path
) -> None:
    path = tmp_path / "m.jsonl"
    measurement = _measurement(kind)
    sink = JsonlMeasurementSink(path)

    await sink.record(measurement)

    (envelope,) = MeasurementLog().read(path)
    payload = envelope["payload"]
    assert isinstance(payload, Mapping)
    assert MeasurementCodec().decode(payload) == measurement
    assert sink.path == path


async def test_recording_twice_keeps_one_record(tmp_path: Path) -> None:
    path = tmp_path / "m.jsonl"
    sink, measurement = JsonlMeasurementSink(path), _measurement()

    await sink.record(measurement)
    await sink.record(measurement)

    assert len(MeasurementLog().read(path)) == 1


async def test_a_scoped_measurement_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "m.jsonl"
    scoped = _measurement(scope=MeasurementScope(uuid4(), 1, Phase.BUILD, uuid4()))

    with pytest.raises(ValueError, match="keeps no project scope"):
        await JsonlMeasurementSink(path).record(scoped)

    assert not path.exists()


class _FullDisk:
    def append(self, payload: Mapping[str, object], path: Path) -> int:
        raise OSError("no space")

    def read(self, path: Path) -> tuple[Mapping[str, object], ...]:
        return ()


async def test_a_log_failure_reaches_the_caller(tmp_path: Path) -> None:
    sink = JsonlMeasurementSink(tmp_path / "m.jsonl", log=_FullDisk())

    with pytest.raises(OSError, match="no space"):
        await sink.record(_measurement())


def test_the_sink_satisfies_its_interfaces(tmp_path: Path) -> None:
    sink = JsonlMeasurementSink(tmp_path / "m.jsonl")

    assert isinstance(sink, MeasurementPortInterface)
    assert isinstance(sink, JsonlMeasurementSinkInterface)
