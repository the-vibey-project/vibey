# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loops' ledger and measurement vocabulary (ADR-0046 sections 2, 3 and 10, 8.g).

Four pure values: why one adapter of the pool could not take a job (`AdapterExclusion`), what a
paid selection declares (`PaidFallbackDeclaration`, sub-doctrine 8.a), what a route decision
writes to the ledger (`LoopRoutedRecord`), and one measured fact about a loop
(`LoopMeasurement`, 8.g). Every payload is JSON-safe and carries no clock-derived deadline:
non-negotiable 2 keeps a capacity time out of any record that crosses a process boundary or
lands in a durable one. The module is pure -- every `at` and `latency_ms` is supplied by the
caller; nothing here reads a clock.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from vibey.domain.engine.loop import LoopId


class ExclusionReason(StrEnum):
    """Why an adapter could not take a job: the eight reasons ADR-0046 section 2 lists, then
    `NO_WEIGHT` -- eligible, but its effective weight rounded to 0 (ADR-0005's SWRR), so that
    "eligible but never selected" is told apart from every excluding rule."""

    NO_HEALTH_ROW = "no_health_row"
    NOT_INSTALLED = "not_installed"
    CONFORMANCE_FAILED = "conformance_failed"
    AUTHENTICATION_STALE = "authentication_stale"
    CIRCUIT_OPEN = "circuit_open"
    EXCLUDED_BY_JOB = "excluded_by_job"
    MISSING_CAPABILITY = "missing_capability"
    UNROUTABLE = "unroutable"
    NO_WEIGHT = "no_weight"


@dataclass(frozen=True, slots=True)
class AdapterExclusion:
    """Why one adapter of the pool could not take a job (ADR-0046 §2). ``capacity_state``
    names a capacity type by its class name only (non-negotiable 2: never a time or a
    credit count), and is set only for ``CIRCUIT_OPEN``."""

    engine_id: str
    reason: ExclusionReason
    capacity_state: str | None = None
    detail: str = ""

    def to_payload(self) -> dict[str, object]:
        return {
            "engine_id": self.engine_id,
            "reason": self.reason.value,
            "capacity_state": self.capacity_state,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class PaidFallbackDeclaration:
    """What a paid selection declares (ADR-0046 §2, sub-doctrine 8.a): the paid engine
    chosen, how it was invoked, and every sovereign adapter the pool held with the reason
    each could not take the job. ``loop_id`` and ``rule`` are fixed: this record only ever
    fires when the loop is paidloop, and the rule it enforces never changes."""

    engine_id: str
    invocation: str
    sovereign: tuple[AdapterExclusion, ...]
    loop_id: str = "paidloop"
    rule: str = "sub-doctrine 8.a"

    def __post_init__(self) -> None:
        if self.invocation not in {"subprocess", "service"}:
            raise ValueError(
                f"PaidFallbackDeclaration.invocation must be 'subprocess' or 'service', "
                f"got {self.invocation!r}"
            )

    def to_payload(self) -> dict[str, object]:
        return {
            "loop_id": self.loop_id,
            "engine_id": self.engine_id,
            "invocation": self.invocation,
            "sovereign_adapters": [exclusion.to_payload() for exclusion in self.sovereign],
            "rule": self.rule,
        }


@dataclass(frozen=True, slots=True)
class LoopRoutedRecord:
    """What a route decision writes to the ledger (ADR-0046 §3): the route's measurements
    travel with it (decision D9), so the ledger and the loop's own measurement log agree on
    one set of numbers for the same route."""

    route_id: UUID
    loop_id: LoopId
    engine_id: str
    seat: str
    model: str | None
    switched: bool
    reason: str
    route_ms: float
    seat_depth: int | None
    seat_oldest_wait_seconds: float | None

    def to_payload(self) -> dict[str, object]:
        return {
            "route_id": str(self.route_id),
            "loop_id": self.loop_id.value,
            "engine_id": self.engine_id,
            "seat": self.seat,
            "model": self.model,
            "switched": self.switched,
            "reason": self.reason,
            "route_ms": self.route_ms,
            "seat_depth": self.seat_depth,
            "seat_oldest_wait_seconds": self.seat_oldest_wait_seconds,
        }


class MeasurementSubject(StrEnum):
    """One kind of thing 8.g asks a loop to measure about itself."""

    ROUTE = "route"
    RUN = "run"
    REJECT = "reject"
    SWITCH = "switch"
    PROBE = "probe"
    DEAD_LETTER = "dead_letter"


@dataclass(frozen=True, slots=True)
class LoopMeasurement:
    """One measured fact about a loop (8.g): every loop-service lane records into this one
    shape, appended to the loop's own ``measurements.jsonl`` (lane loops-result-store) and
    logged as ``loop_measured``. ``at`` is supplied by the caller's clock: this module never
    reads one. Every optional field defaults to ``None`` (or ``""`` for ``outcome``) so a
    caller states only what it measured -- a REJECT has no ``latency_ms``, a SWITCH has no
    ``engine_id``."""

    loop_id: LoopId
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
