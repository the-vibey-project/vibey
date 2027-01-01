# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The measurement vocabulary, its codec and the ledger kind (#642, sub-doctrine 8.g)."""

from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import pytest

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.malformed_measurement import MalformedMeasurement
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.models.unrecognized_measured_outcome import (
    UnrecognizedMeasuredOutcome,
)
from vibey.domain.engine.models.unrecognized_metric import UnrecognizedMetric
from vibey.domain.engine.models.unrecognized_subject_kind import UnrecognizedSubjectKind
from vibey.domain.engine.services.interfaces.latency_summary_interface import (
    LatencySummaryInterface,
)
from vibey.domain.engine.services.interfaces.measurement_codec_interface import (
    MeasurementCodecInterface,
)
from vibey.domain.engine.services.interfaces.measurement_series_interface import (
    MeasurementSeriesInterface,
)
from vibey.domain.engine.services.latency_summary import LatencySummary
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.domain.engine.services.measurement_series import MeasurementSeries
from vibey.domain.engine.services.publication_policy import PublicationPolicy

from .test_publication_policy import _event

T0 = datetime(2026, 9, 18, 12, 0, tzinfo=UTC)
CODEC = MeasurementCodec()


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "schema": "vibey.measurement/1",
        "measurement_id": str(uuid4()),
        "subject": {"kind": "lane", "name": "gptoss:20b"},
        "instance": "host-1",
        "outcome": "ok",
        "started_at": "2026-09-18T12:00:00+00:00",
        "ended_at": "2026-09-18T12:00:02+00:00",
        "readings": {m.value: 1.0 for m in Metric},
        "detail": "",
        "causation_id": str(uuid4()),
    }
    payload.update(overrides)
    return payload


def _measurement(**overrides: object) -> Measurement:
    fields: dict[str, object] = {
        "measurement_id": uuid4(),
        "subject": MeasuredSubject(SubjectKind.LANE, "x"),
        "outcome": MeasuredOutcome.OK,
        "started_at": T0,
        "ended_at": T0 + timedelta(seconds=2),
    }
    fields.update(overrides)
    return Measurement(**fields)  # type: ignore[arg-type]


def test_fleet_project_id_is_the_documented_uuid5() -> None:
    url = "https://the-vibey-project.github.io/vibey/fleet-ledger"
    assert uuid5(NAMESPACE_URL, url) == MeasurementScope.FLEET_PROJECT_ID
    assert UUID("c457a9aa-2389-5143-b499-7330040326c8") == MeasurementScope.FLEET_PROJECT_ID


@pytest.mark.parametrize("kind", list(SubjectKind))
def test_every_subject_kind_round_trips_with_every_metric(kind: SubjectKind) -> None:
    payload = _payload(subject={"kind": kind.value, "name": "queue:job"})
    assert CODEC.encode(CODEC.decode(payload)) == payload


def test_a_payload_without_optional_fields_decodes_to_empty_ones() -> None:
    payload = _payload(causation_id=None)
    del payload["instance"], payload["detail"]
    found = CODEC.decode(payload)
    assert (found.instance, found.detail, found.causation_id) == ("", "", None)
    assert CODEC.encode(found)["causation_id"] is None


def test_decode_keeps_unknown_values_as_their_text() -> None:
    found = CODEC.decode(
        _payload(
            subject={"kind": "satellite", "name": "s"},
            outcome="warped",
            readings={"joules": 1},
        )
    )
    assert found.subject.kind == UnrecognizedSubjectKind("satellite")
    assert found.outcome == UnrecognizedMeasuredOutcome("warped")
    assert found.readings[0].metric == UnrecognizedMetric("joules")


@pytest.mark.parametrize(
    "overrides",
    [
        {"subject": {"kind": "satellite", "name": "s"}},
        {"outcome": "warped"},
        {"readings": {"joules": 1}},
    ],
)
def test_encode_refuses_unrecognized_values(overrides: dict[str, object]) -> None:
    found = CODEC.decode(_payload(**overrides))
    with pytest.raises(ValueError, match="a writer names only values this vibey knows"):
        CODEC.encode(found)


def test_decode_ignores_unknown_top_level_keys() -> None:
    assert CODEC.decode(_payload(_redactions=[], future=1)).outcome is MeasuredOutcome.OK


@pytest.mark.parametrize(
    "overrides",
    [
        {"measurement_id": None},
        {"measurement_id": "nope"},
        {"started_at": "2026-09-18T12:00:00"},
        {"ended_at": "2026-09-18T11:00:00+00:00"},
        {"started_at": 3},
        {"readings": []},
        {"schema": "other/1"},
        {"schema": 1},
        {"subject": "lane"},
        {"subject": {"name": "x"}},
        {"detail": 4},
        {"causation_id": "nope"},
    ],
)
def test_decode_rejects_malformed_payloads(overrides: dict[str, object]) -> None:
    with pytest.raises(MalformedMeasurement, match="measurement field"):
        CODEC.decode(_payload(**overrides))


def test_decode_rejects_a_missing_field() -> None:
    payload = _payload()
    del payload["measurement_id"]
    with pytest.raises(MalformedMeasurement, match="'measurement_id': is missing"):
        CODEC.decode(payload)


@pytest.mark.parametrize(
    "overrides",
    [
        {"started_at": datetime(2026, 1, 1)},
        {"ended_at": datetime(2030, 1, 1)},
        {"ended_at": T0 - timedelta(seconds=1)},
        {"readings": (Reading(Metric.COUNT, 1), Reading(Metric.COUNT, 2))},
        {"readings": tuple(Reading(UnrecognizedMetric(f"m{i}"), 1) for i in range(65))},
        {"detail": "d" * 501},
        {"instance": "i" * 201},
        {"instance": "\x07"},
    ],
)
def test_measurement_invariants(overrides: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        _measurement(**overrides)


@pytest.mark.parametrize("name", ["", "  ", "\x07", "n" * 201])
def test_a_subject_needs_a_clean_short_name(name: str) -> None:
    with pytest.raises(ValueError):
        MeasuredSubject(SubjectKind.LANE, name)


def test_readings_are_sorted_and_read_by_member() -> None:
    found = _measurement(
        readings=(Reading(Metric.TURNS, 3), Reading(Metric.COUNT, 2)),
    )
    assert [r.metric for r in found.readings] == [Metric.COUNT, Metric.TURNS]
    assert found.by_metric.get(Metric.TURNS) == 3.0
    assert found.by_metric.get(Metric.DEPTH) is None
    assert found.duration_seconds == 2.0


def test_scope_requires_a_positive_cycle() -> None:
    assert MeasurementScope(uuid4(), 1, Phase.BUILD).job_id is None
    with pytest.raises(ValueError):
        MeasurementScope(uuid4(), 0, Phase.BUILD)


def test_latency_summary_nearest_rank() -> None:
    samples = [i / 10 for i in range(1, 11)]
    readings = LatencySummary().readings(samples, errors=2, window_seconds=5)
    assert {r.metric: r.value for r in readings} == {
        Metric.COUNT: 10.0,
        Metric.ERRORS: 2.0,
        Metric.THROUGHPUT_PER_SECOND: 2.0,
        Metric.LATENCY_P50_SECONDS: pytest.approx(0.5),
        Metric.LATENCY_P95_SECONDS: 1.0,
        Metric.LATENCY_P99_SECONDS: 1.0,
        Metric.LATENCY_MAX_SECONDS: 1.0,
    }


def test_latency_summary_without_samples_reports_counts_only() -> None:
    readings = LatencySummary().readings([], errors=0, window_seconds=0)
    assert [r.metric for r in readings] == [Metric.COUNT, Metric.ERRORS]


@pytest.mark.parametrize(("errors", "window"), [(-1, 1.0), (0, -1.0)])
def test_latency_summary_refuses_negative_inputs(errors: int, window: float) -> None:
    with pytest.raises(ValueError):
        LatencySummary().readings([], errors=errors, window_seconds=window)


def test_series_unique_keeps_the_first_of_each_id() -> None:
    first = _measurement()
    again = _measurement(measurement_id=first.measurement_id, detail="again")
    other = _measurement()
    assert MeasurementSeries().unique([first, other, again]) == (first, other)


def test_measurement_recorded_is_a_known_event_kind() -> None:
    parsed = Ledger.event_kind_parser().parse("MeasurementRecorded")
    assert parsed is EventKind.MEASUREMENT_RECORDED


def test_publication_keeps_the_measurement_and_withholds_instance_and_detail() -> None:
    payload = CODEC.encode(
        _measurement(
            subject=MeasuredSubject(SubjectKind.MODEL, "gptoss:20b"),
            instance="build-host",
            detail="private",
        )
    )
    decision = PublicationPolicy.default_policy().decide(
        _event(
            kind=EventKind.MEASUREMENT_RECORDED,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )
    )
    assert decision.record is not None
    published = decision.record.payload
    assert published["subject"] == {"kind": "model", "name": "gptoss:20b"}
    assert "readings" in published
    assert "instance" not in published and "detail" not in published
    assert decision.trim.fields == 2


def test_the_behaviour_classes_satisfy_their_interfaces() -> None:
    assert isinstance(CODEC, MeasurementCodecInterface)
    assert isinstance(LatencySummary(), LatencySummaryInterface)
    assert isinstance(MeasurementSeries(), MeasurementSeriesInterface)


@pytest.mark.parametrize("bad", [-1, True, "1", "[REDACTED]", None, float("nan")])
def test_one_unreadable_reading_costs_only_itself(bad: object) -> None:
    payload = _payload(readings={"count": bad, "turns": 3})

    assert [(r.metric, r.value) for r in CODEC.decode(payload).readings] == [(Metric.TURNS, 3.0)]
    assert CODEC.unreadable(payload) == ("count",)


@pytest.mark.parametrize("readings", [{"turns": 1}, {}, [], None])
def test_readings_with_nothing_unreadable_name_nothing(readings: object) -> None:
    assert CODEC.unreadable(_payload(readings=readings)) == ()


@pytest.mark.parametrize(
    ("value", "said"), [("1", "must be a number"), (True, "must be a number"), (-1, "finite")]
)
def test_a_reading_refuses_what_is_not_a_measured_value(value: object, said: str) -> None:
    with pytest.raises(ValueError, match=said):
        Reading(Metric.COUNT, value)  # type: ignore[arg-type]
