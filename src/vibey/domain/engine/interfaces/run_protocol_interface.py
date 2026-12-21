# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the run protocol (ADR-0046 §3).

Mirrors `vibey/domain/run_protocol.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under TYPE_CHECKING
only. A message Protocol has one read-only property per dataclass field.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from uuid import UUID

    from vibey.domain.engine.engine import Loop
    from vibey.domain.engine.run_protocol import (
        RouteStatus,
        RunControlCommand,
        RunPurpose,
        RunStatus,
    )


@runtime_checkable
class RunSupersedeInterface(Protocol):
    @property
    def key(self) -> str: ...

    @property
    def attempt(self) -> int: ...


@runtime_checkable
class RouteCandidateInterface(Protocol):
    @property
    def engine_id(self) -> str: ...

    @property
    def weight(self) -> int: ...


@runtime_checkable
class RouteRequestInterface(Protocol):
    @property
    def route_id(self) -> UUID: ...

    @property
    def loop_id(self) -> Loop: ...

    @property
    def project_id(self) -> UUID | None: ...

    @property
    def candidates(self) -> tuple[RouteCandidateInterface, ...]: ...

    @property
    def pin(self) -> str | None: ...

    @property
    def model_pin(self) -> str | None: ...

    @property
    def min_context(self) -> int | None: ...

    @property
    def requested_at(self) -> datetime: ...

    @property
    def caller(self) -> str: ...


@runtime_checkable
class RunRoutedInterface(Protocol):
    @property
    def route_id(self) -> UUID: ...

    @property
    def loop_id(self) -> Loop: ...

    @property
    def status(self) -> RouteStatus: ...

    @property
    def engine_id(self) -> str | None: ...

    @property
    def seat(self) -> str | None: ...

    @property
    def model(self) -> str | None: ...

    @property
    def switched(self) -> bool: ...

    @property
    def reason(self) -> str: ...

    @property
    def routed_at(self) -> datetime: ...

    @property
    def route_ms(self) -> float: ...

    @property
    def seat_depth(self) -> int | None: ...

    @property
    def seat_oldest_wait_seconds(self) -> float | None: ...


@runtime_checkable
class RunRequestInterface(Protocol):
    @property
    def run_id(self) -> UUID: ...

    @property
    def loop_id(self) -> Loop: ...

    @property
    def engine_id(self) -> str: ...

    @property
    def route_id(self) -> UUID | None: ...

    @property
    def model_pin(self) -> str | None: ...

    @property
    def purpose(self) -> RunPurpose: ...

    @property
    def args(self) -> tuple[str, ...]: ...

    @property
    def cwd(self) -> str: ...

    @property
    def run_dir(self) -> str | None: ...

    @property
    def supersedes(self) -> RunSupersedeInterface | None: ...

    @property
    def deadline_seconds(self) -> int: ...

    @property
    def start_by(self) -> datetime: ...

    @property
    def capture_output(self) -> bool: ...

    @property
    def requested_at(self) -> datetime: ...

    @property
    def caller(self) -> str: ...


@runtime_checkable
class RunAcceptedInterface(Protocol):
    @property
    def run_id(self) -> UUID: ...

    @property
    def loop_id(self) -> Loop: ...

    @property
    def engine_id(self) -> str: ...

    @property
    def seat(self) -> str: ...

    @property
    def model(self) -> str | None: ...

    @property
    def instance(self) -> str: ...

    @property
    def pid(self) -> int | None: ...

    @property
    def started_at(self) -> datetime: ...

    @property
    def queued_seconds(self) -> float: ...


@runtime_checkable
class RunProgressInterface(Protocol):
    @property
    def run_id(self) -> UUID: ...

    @property
    def seq(self) -> int: ...

    @property
    def line(self) -> str: ...


@runtime_checkable
class RunResultInterface(Protocol):
    @property
    def run_id(self) -> UUID: ...

    @property
    def status(self) -> RunStatus: ...

    @property
    def exit_code(self) -> int | None: ...

    @property
    def meta_status(self) -> str | None: ...

    @property
    def started_at(self) -> datetime | None: ...

    @property
    def finished_at(self) -> datetime: ...

    @property
    def detail(self) -> str: ...

    @property
    def stdout(self) -> str | None: ...

    @property
    def stderr(self) -> str | None: ...

    @property
    def cached_at(self) -> datetime | None: ...


@runtime_checkable
class RunControlInterface(Protocol):
    @property
    def run_id(self) -> UUID | None: ...

    @property
    def command(self) -> RunControlCommand: ...

    @property
    def text(self) -> str | None: ...

    @property
    def supersedes(self) -> RunSupersedeInterface | None: ...


@runtime_checkable
class RunQueueNamesInterface(Protocol):
    """The exchanges, queues and routing keys the run protocol travels on."""

    @property
    def prefix(self) -> str: ...

    def runs_exchange(self) -> str: ...

    def dead_exchange(self) -> str: ...

    def control_exchange(self) -> str: ...

    def intake_queue(self, loop: Loop) -> str: ...

    def intake_key(self, loop: Loop) -> str: ...

    def seat_queue(self, loop: Loop, seat: str) -> str: ...

    def seat_key(self, loop: Loop, seat: str) -> str: ...

    def probe_queue(self, loop: Loop) -> str: ...

    def probe_key(self, loop: Loop) -> str: ...

    def intake_dead_queue(self, loop: Loop) -> str: ...

    def seat_dead_queue(self, loop: Loop, seat: str) -> str: ...

    def control_keys(self, loop: Loop) -> tuple[str, str]: ...

    def queue_arguments(
        self, *, dead_key: str, delivery_limit: int, consumer_timeout_seconds: int
    ) -> dict[str, object]: ...
