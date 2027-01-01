# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import math
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Final
from uuid import UUID

from vibey.domain.engine.models.malformed_measurement import MalformedMeasurement
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.models.unrecognized_measured_outcome import (
    UnrecognizedMeasuredOutcome,
)
from vibey.domain.engine.models.unrecognized_metric import UnrecognizedMetric
from vibey.domain.engine.models.unrecognized_subject_kind import UnrecognizedSubjectKind
from vibey.domain.engine.services.interfaces.measurement_codec_interface import (
    MeasurementCodecInterface,
)
from vibey.domain.engine.services.stored_value_parser import StoredValueParser


class MeasurementCodec(MeasurementCodecInterface):
    """Turns a `Measurement` into its ledger payload and back.

    Readers are forward compatible and writers strict (vibey#275, vibey#287). The
    round trip is exact for payloads this encoder wrote.
    """

    SCHEMA: Final = "vibey.measurement/1"
    SCHEMA_PREFIX: Final = "vibey.measurement/"
    SUBJECT_KIND_PARSER: Final = StoredValueParser(SubjectKind, UnrecognizedSubjectKind)
    METRIC_PARSER: Final = StoredValueParser(Metric, UnrecognizedMetric)
    OUTCOME_PARSER: Final = StoredValueParser(MeasuredOutcome, UnrecognizedMeasuredOutcome)

    def encode(self, measurement: Measurement) -> dict[str, object]:
        kind = self._known(measurement.subject.kind, SubjectKind)
        outcome = self._known(measurement.outcome, MeasuredOutcome)
        readings = {self._known(r.metric, Metric): r.value for r in measurement.readings}
        causation = measurement.causation_id
        return {
            "schema": self.SCHEMA,
            "measurement_id": str(measurement.measurement_id),
            "subject": {"kind": kind, "name": measurement.subject.name},
            "instance": measurement.instance,
            "outcome": outcome,
            "started_at": measurement.started_at.isoformat(),
            "ended_at": measurement.ended_at.isoformat(),
            "readings": readings,
            "detail": measurement.detail,
            "causation_id": None if causation is None else str(causation),
        }

    def decode(self, payload: Mapping[str, object]) -> Measurement:
        schema = payload.get("schema")
        if not isinstance(schema, str) or not schema.startswith(self.SCHEMA_PREFIX):
            raise self._malformed("schema", f"{schema!r} is not a measurement schema")
        measurement_id = self._field(payload, "measurement_id", self._uuid)
        subject = self._field(payload, "subject", self._subject)
        outcome = self.OUTCOME_PARSER.parse(self._field(payload, "outcome", self._text))
        started_at = self._field(payload, "started_at", self._time)
        ended_at = self._field(payload, "ended_at", self._time)
        readings = self._field(payload, "readings", self._readings)
        instance = self._optional(payload, "instance", self._text, "")
        detail = self._optional(payload, "detail", self._text, "")
        causation = None
        if payload.get("causation_id") is not None:
            causation = self._field(payload, "causation_id", self._uuid)
        try:
            return Measurement(
                measurement_id=measurement_id,
                subject=subject,
                outcome=outcome,
                started_at=started_at,
                ended_at=ended_at,
                readings=readings,
                instance=instance,
                detail=detail,
                causation_id=causation,
            )
        except (ValueError, TypeError) as error:
            raise self._malformed("measurement", str(error)) from error

    @staticmethod
    def _known(value: object, members: type) -> str:
        if not isinstance(value, members):
            raise ValueError(f"a writer names only values this vibey knows; {value!r} is not one")
        return str(value)

    @staticmethod
    def _malformed(name: str, reason: str) -> MalformedMeasurement:
        return MalformedMeasurement(f"measurement field {name!r}: {reason}")

    def _field[T](self, payload: Mapping[str, object], name: str, read: Callable[[object], T]) -> T:
        if name not in payload:
            raise self._malformed(name, "is missing")
        try:
            return read(payload[name])
        except (ValueError, TypeError, KeyError) as error:
            raise self._malformed(name, str(error)) from error

    def _optional[T](
        self, payload: Mapping[str, object], name: str, read: Callable[[object], T], default: T
    ) -> T:
        return self._field(payload, name, read) if name in payload else default

    @staticmethod
    def _text(value: object) -> str:
        if not isinstance(value, str):
            raise TypeError("must be text")
        return value

    def _uuid(self, value: object) -> UUID:
        return UUID(self._text(value))

    def _time(self, value: object) -> datetime:
        return datetime.fromisoformat(self._text(value))

    def _subject(self, value: object) -> MeasuredSubject:
        if not isinstance(value, Mapping):
            raise TypeError("must be an object")
        kind = self.SUBJECT_KIND_PARSER.parse(self._text(value["kind"]))
        return MeasuredSubject(kind, self._text(value["name"]))

    def _readings(self, value: object) -> tuple[Reading, ...]:
        if not isinstance(value, Mapping):
            raise TypeError("must be an object")
        # Each reading stands alone: one that cannot be read is left out (`unreadable`
        # names it), and the rest of the record, its outcome included, still counts.
        return tuple(
            Reading(self.METRIC_PARSER.parse(self._text(k)), v)
            for k, v in value.items()
            if self._readable(v)
        )

    def unreadable(self, payload: Mapping[str, object]) -> tuple[str, ...]:
        """The names of the readings `decode` leaves out of this payload."""
        readings = payload.get("readings")
        if not isinstance(readings, Mapping):
            return ()
        return tuple(sorted(str(k) for k, v in readings.items() if not self._readable(v)))

    @staticmethod
    def _readable(value: object) -> bool:
        """A number `Reading` accepts."""
        if isinstance(value, bool) or not isinstance(value, int | float):
            return False
        return math.isfinite(value) and value >= 0
