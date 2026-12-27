# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The loop's measurement log seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path

    from vibey.domain.engine.models.loop_measurement import LoopMeasurement


@runtime_checkable
class LoopMeasurementLogInterface(Protocol):
    """A loop's append-only record of what the caller never sees (8.g)."""

    @property
    def path(self) -> Path:
        """The file the measurements are appended to."""
        ...

    def record(self, measurement: LoopMeasurement) -> None:
        """Append one measurement and log it."""
        ...
