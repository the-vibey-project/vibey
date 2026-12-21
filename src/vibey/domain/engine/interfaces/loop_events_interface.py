# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the loops' ledger and measurement records.

Mirrors `vibey/domain/loop_events.py` (ADR-0016). Interfaces declare; they never consume. The
domain types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from vibey.domain.engine.loop import LoopId
    from vibey.domain.engine.loop_events import (
        AdapterExclusion,
        ExclusionReason,
        MeasurementSubject,
    )


@runtime_checkable
class AdapterExclusionInterface(Protocol):
    """Why one adapter of the pool could not take a job."""

    @property
    def engine_id(self) -> str: ...

    @property
    def reason(self) -> ExclusionReason: ...

    @property
    def capacity_state(self) -> str | None: ...

    @property
    def detail(self) -> str: ...

    def to_payload(self) -> dict[str, object]: ...


@runtime_checkable
class PaidFallbackDeclarationInterface(Protocol):
    """What a paid selection declares: the engine, how it ran, and the sovereign refusals."""

    @property
    def engine_id(self) -> str: ...

    @property
    def invocation(self) -> str: ...

    @property
    def sovereign(self) -> tuple[AdapterExclusion, ...]: ...

    @property
    def loop_id(self) -> str: ...

    @property
    def rule(self) -> str: ...

    def to_payload(self) -> dict[str, object]: ...


@runtime_checkable
class LoopRoutedRecordInterface(Protocol):
    """What a route decision writes to the ledger."""

    @property
    def route_id(self) -> UUID: ...

    @property
    def loop_id(self) -> LoopId: ...

    @property
    def engine_id(self) -> str: ...

    @property
    def seat(self) -> str: ...

    @property
    def model(self) -> str | None: ...

    @property
    def switched(self) -> bool: ...

    @property
    def reason(self) -> str: ...

    @property
    def route_ms(self) -> float: ...

    @property
    def seat_depth(self) -> int | None: ...

    @property
    def seat_oldest_wait_seconds(self) -> float | None: ...

    def to_payload(self) -> dict[str, object]: ...


@runtime_checkable
class LoopMeasurementInterface(Protocol):
    """One measured fact about a loop."""

    @property
    def loop_id(self) -> LoopId: ...

    @property
    def subject(self) -> MeasurementSubject: ...

    @property
    def at(self) -> datetime: ...

    @property
    def seat(self) -> str | None: ...

    @property
    def engine_id(self) -> str | None: ...

    @property
    def model(self) -> str | None: ...

    @property
    def latency_ms(self) -> float | None: ...

    @property
    def waited_seconds(self) -> float | None: ...

    @property
    def queue_depth(self) -> int | None: ...

    @property
    def outcome(self) -> str: ...

    def to_record(self) -> dict[str, object]: ...
