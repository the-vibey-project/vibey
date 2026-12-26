# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What every wrapped surface is: the port it wraps, and the meter that times it (#663)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.interfaces.surface_meter_interface import (
        SurfaceMeterInterface,
    )


class MeasuredSurface:
    """Declares no port method itself: `SurfaceMeter` builds those, per Protocol."""

    def __init__(self, surface: str, inner: object, meter: SurfaceMeterInterface) -> None:
        self._surface = surface
        self._inner = inner
        self._meter = meter

    @property
    def surface(self) -> str:
        return self._surface

    @property
    def inner(self) -> object:
        return self._inner

    @property
    def meter(self) -> SurfaceMeterInterface:
        return self._meter
