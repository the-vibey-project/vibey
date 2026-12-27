# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchMeasurement` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class DispatchMeasurementInterface(Protocol):
    @property
    def contention(self) -> float: ...

    def payload(self) -> dict[str, object]: ...

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> DispatchMeasurementInterface | None:
        """A stored measurement, or None for one this version cannot read -- an invalid measurement is no measurement (ADR-0074)."""
        ...
