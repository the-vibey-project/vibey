# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seam every measuring component takes (8.g); interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.measurement import Measurement


@runtime_checkable
class MeasurementPortInterface(Protocol):
    """Records one measurement (8.g). Implementations: the ledger sink, the family
    telemetry sink, a fan-out over several, and the in-memory fake."""

    async def record(self, measurement: Measurement) -> None: ...
