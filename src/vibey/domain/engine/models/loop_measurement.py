# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime

from vibey.domain.engine.models.measurement_subject import MeasurementSubject
from vibey.domain.engine.services.engine_loop import EngineLoop


@dataclass(frozen=True, slots=True)
class LoopMeasurement:
    """One measured fact about a loop (8.g): every loop-service lane records into this one
    shape, appended to the loop's own ``measurements.jsonl`` (lane loops-result-store) and
    logged as ``loop_measured``. ``at`` is supplied by the caller's clock: this module never
    reads one. Every optional field defaults to ``None`` (or ``""`` for ``outcome``) so a
    caller states only what it measured -- a REJECT has no ``latency_ms``, a SWITCH has no
    ``engine_id``."""

    loop_id: EngineLoop.LoopId
    subject: MeasurementSubject
    at: datetime
    seat: str | None
    engine_id: str | None
    model: str | None
    latency_ms: float | None = None
    waited_seconds: float | None = None
    queue_depth: int | None = None
    outcome: str = ""

    def __post_init__(self) -> None:
        if self.at.utcoffset() is None:
            raise ValueError("LoopMeasurement.at must be timezone-aware")

    def to_record(self) -> dict[str, object]:
        return {
            "loop_id": self.loop_id.value,
            "subject": self.subject.value,
            "at": self.at.isoformat(),
            "seat": self.seat,
            "engine_id": self.engine_id,
            "model": self.model,
            "latency_ms": self.latency_ms,
            "waited_seconds": self.waited_seconds,
            "queue_depth": self.queue_depth,
            "outcome": self.outcome,
        }
