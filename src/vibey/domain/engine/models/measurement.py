# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar
from uuid import UUID

from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.unrecognized_measured_outcome import StoredMeasuredOutcome
from vibey.domain.engine.models.unrecognized_metric import StoredMetric


@dataclass(frozen=True, slots=True)
class Measurement:
    """One measurement (8.g): what was measured, how it ended, when, and its readings.

    The scope is the event's own columns, never part of the payload.
    """

    MAX_NAME_CHARS: ClassVar[int] = 200
    MAX_DETAIL_CHARS: ClassVar[int] = 500
    MAX_READINGS: ClassVar[int] = 64

    measurement_id: UUID
    subject: MeasuredSubject
    outcome: StoredMeasuredOutcome
    started_at: datetime
    ended_at: datetime
    readings: tuple[Reading, ...] = ()
    instance: str = ""
    detail: str = ""
    causation_id: UUID | None = None
    scope: MeasurementScope | None = None

    def __post_init__(self) -> None:
        if self.started_at.utcoffset() is None or self.ended_at.utcoffset() is None:
            raise ValueError("a measurement's times must be timezone-aware")
        if self.ended_at < self.started_at:
            raise ValueError("a measurement cannot end before it starts")
        if len(self.readings) > self.MAX_READINGS:
            raise ValueError(f"a measurement takes at most {self.MAX_READINGS} readings")
        seen: set[str] = set()
        for reading in self.readings:
            if str(reading.metric) in seen:
                raise ValueError(f"metric {reading.metric} is read twice")
            seen.add(str(reading.metric))
        if len(self.instance) > self.MAX_NAME_CHARS or any(c < " " for c in self.instance):
            raise ValueError("an instance is short text without control characters")
        if len(self.detail) > self.MAX_DETAIL_CHARS:
            raise ValueError(f"a detail is at most {self.MAX_DETAIL_CHARS} characters")
        object.__setattr__(
            self, "readings", tuple(sorted(self.readings, key=lambda r: str(r.metric)))
        )

    @property
    def duration_seconds(self) -> float:
        return (self.ended_at - self.started_at).total_seconds()

    @property
    def by_metric(self) -> Mapping[StoredMetric, float]:
        """The readings keyed by metric: `by_metric.get(Metric.COUNT)`."""
        return {r.metric: r.value for r in self.readings}
