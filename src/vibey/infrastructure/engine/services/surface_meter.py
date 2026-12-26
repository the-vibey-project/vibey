# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every surface is measured (8.g, #663). One ledger event per call would put a database
append on a cache read, so each operation's latencies are kept in memory and stated once
per period as a summary."""

from __future__ import annotations

import inspect
import time
from collections.abc import Callable
from typing import Any, TypeVar, cast
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.latency_summary import LatencySummary
from vibey.infrastructure.engine.models.measured_surface import MeasuredSurface
from vibey.infrastructure.engine.services.interfaces.surface_meter_interface import (
    SurfaceMeterInterface,
)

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
    ) -> None:
        self._clock = clock
        self._monotonic = monotonic
        self._instance = instance
        self._ids = ids
        self._opened = clock.now()
        self._samples: dict[tuple[str, str], list[float]] = {}
        self._errors: dict[tuple[str, str], int] = {}
        self._classes: dict[type, type[MeasuredSurface]] = {}

    @property
    def name(self) -> str:
        return "surfaces"

    @property
    def monotonic(self) -> Callable[[], float]:
        return self._monotonic

    def wrap(self, surface: str, port: P, protocol: type[P]) -> P:
        """`port`, timed: an instance of `protocol` that forwards every member to it."""
        cls = self._classes.get(protocol)
        if cls is None:
            cls = self._classes[protocol] = self._measured_class(protocol)
        return cast("P", cls(surface, port, self))

    def observe(self, surface: str, operation: str, seconds: float, *, failed: bool) -> None:
        key = (surface, operation)
        self._samples.setdefault(key, []).append(seconds)
        self._errors[key] = self._errors.get(key, 0) + failed

    async def collect(self) -> tuple[Measurement, ...]:
        """One measurement per operation called since the last collect; then a new window."""
        now = self._clock.now()
        samples, self._samples = self._samples, {}
        errors, self._errors = self._errors, {}
        opened, self._opened = self._opened, now
        window = (now - opened).total_seconds()
        return tuple(
            Measurement(
                measurement_id=self._ids(),
                subject=MeasuredSubject(SubjectKind.SURFACE, f"{surface}.{operation}"),
                outcome=MeasuredOutcome.FAILED if errors[key] else MeasuredOutcome.OK,
                started_at=opened,
                ended_at=now,
                readings=LatencySummary().readings(
                    samples[key], errors=errors[key], window_seconds=window
                ),
                instance=self._instance,
                detail=f"{errors[key]} of {len(samples[key])} calls failed" if errors[key] else "",
            )
            for key in sorted(samples)
            for surface, operation in (key,)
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
