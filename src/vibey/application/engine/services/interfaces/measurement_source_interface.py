# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Something sampled on a period (8.g); interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.measurement import Measurement


@runtime_checkable
class MeasurementSourceInterface(Protocol):
    """A queue, a surface window or a model runtime that is asked for its measurements."""

    @property
    def name(self) -> str: ...

    async def collect(self) -> tuple[Measurement, ...]: ...
