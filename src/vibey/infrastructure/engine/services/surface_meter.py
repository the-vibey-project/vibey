# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every surface is measured (8.g, #663). One ledger event per call would put a database
append on a cache read, so each operation's calls are summed in memory and stated once per
period. The memory is bounded: a process that never collects does not grow."""

from __future__ import annotations

import inspect
import random
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any, TypeVar, cast
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.latency_summary import LatencySummary
from vibey.infrastructure.engine.models.measured_surface import MeasuredSurface
from vibey.infrastructure.engine.services.interfaces.latency_window_interface import (
    LatencyWindowInterface,
)
from vibey.infrastructure.engine.services.interfaces.surface_meter_interface import (
    SurfaceMeterInterface,
)
from vibey.infrastructure.engine.services.latency_window import LatencyWindow

P = TypeVar("P")


class SurfaceMeter(SurfaceMeterInterface):
    """A wrapper per port, and a measurement source over what the wrappers saw."""

    def __init__(
        self,
        *,
        clock: ClockInterface,
        monotonic: Callable[[], float] = time.monotonic,
        instance: str = "",
        ids: Callable[[], UUID] = uuid4,
        sample_limit: int = 1_024,
        randbelow: Callable[[int], int] = random.randrange,
    ) -> None:
        if sample_limit < 1:
            raise ValueError("a meter keeps at least one sample per operation")
        self._sample_limit = sample_limit
        self._randbelow = randbelow
        self._clock = clock
        self._monotonic = monotonic
        self._instance = instance
        self._ids = ids
        self._opened = clock.now()
        self._windows: dict[tuple[str, str], LatencyWindowInterface] = {}
        self._classes: dict[type, type[MeasuredSurface]] = {}

    @property
    def name(self) -> str:
        return "surfaces"

    @property
    def monotonic(self) -> Callable[[], float]:
        return self._monotonic

    @property
    def retained(self) -> int:
        """How many latencies are held right now."""
        return sum(len(window.samples) for window in self._windows.values())

    def wrap(self, surface: str, port: P, protocol: type) -> P:
        """`port`, timed: an instance of `protocol` that forwards every member to it."""
        cls = self._classes.get(protocol)
        if cls is None:
            cls = self._classes[protocol] = self._measured_class(protocol)
        return cast("P", cls(surface, port, self))

    def observe(self, surface: str, operation: str, seconds: float, *, failed: bool) -> None:
        key = (surface, operation)
        window = self._windows.get(key)
        if window is None:
            window = self._windows[key] = LatencyWindow(
                limit=self._sample_limit, randbelow=self._randbelow
            )
        window.add(seconds, failed=failed)

    async def collect(self) -> tuple[Measurement, ...]:
        """One measurement per operation called since the last collect; then a new window."""
        now = self._clock.now()
        windows, self._windows = self._windows, {}
        opened, self._opened = self._opened, now
        seconds = (now - opened).total_seconds()
        return tuple(
            self._measurement(surface, operation, windows[surface, operation], opened, now, seconds)
            for surface, operation in sorted(windows)
        )

    def _measurement(
        self,
        surface: str,
        operation: str,
        window: LatencyWindowInterface,
        opened: datetime,
        now: datetime,
        seconds: float,
    ) -> Measurement:
        said: list[str] = []
        if window.errors:
            said.append(f"{window.errors} of {window.calls} calls failed")
        if window.calls > len(window.samples):
            said.append(f"percentiles from {len(window.samples)} sampled calls")
        return Measurement(
            measurement_id=self._ids(),
            subject=MeasuredSubject(SubjectKind.SURFACE, f"{surface}.{operation}"),
            outcome=MeasuredOutcome.FAILED if window.errors else MeasuredOutcome.OK,
            started_at=opened,
            ended_at=now,
            readings=LatencySummary().readings(
                window.samples,
                errors=window.errors,
                window_seconds=seconds,
                count=window.calls,
                slowest=window.slowest,
            ),
            instance=self._instance,
            detail="; ".join(said),
        )

    def _measured_class(self, protocol: type) -> type[MeasuredSurface]:
        names = sorted(
            {
                name
                for base in protocol.__mro__
                if base.__dict__.get("_is_protocol")
                for name in vars(base)
                if not name.startswith("_")
            }
        )
        namespace: dict[str, Any] = {}
        for name in names:
            if not inspect.iscoroutinefunction(getattr(protocol, name)):
                raise TypeError(
                    f"{protocol.__name__}.{name} is not async; "
                    "the surface meter times async operations only"
                )
            namespace[name] = self._timed(name)
        return type(f"Measured{protocol.__name__}", (MeasuredSurface,), namespace)

    def _timed(self, operation: str) -> Callable[..., Any]:
        async def timed(wrapped: MeasuredSurface, *args: Any, **kwargs: Any) -> Any:
            meter = wrapped.meter
            start = meter.monotonic()
            failed = True
            try:
                result = await getattr(wrapped.inner, operation)(*args, **kwargs)
                failed = False
                return result
            finally:
                meter.observe(wrapped.surface, operation, meter.monotonic() - start, failed=failed)

        timed.__name__ = operation
        return timed
