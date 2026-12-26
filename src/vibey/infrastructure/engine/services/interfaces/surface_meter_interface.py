# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceMeter` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, TypeVar, runtime_checkable

from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)

P = TypeVar("P")


@runtime_checkable
class SurfaceMeterInterface(MeasurementSourceInterface, Protocol):
    @property
    def monotonic(self) -> Callable[[], float]: ...

    @property
    def retained(self) -> int: ...

    def wrap(self, surface: str, port: P, protocol: type) -> P: ...

    def observe(self, surface: str, operation: str, seconds: float, *, failed: bool) -> None: ...
