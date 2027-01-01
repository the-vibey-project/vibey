# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for a measurement as a ledger payload; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.measurement import Measurement


@runtime_checkable
class MeasurementCodecInterface(Protocol):
    def encode(self, measurement: Measurement) -> dict[str, object]:
        """The payload of a `MeasurementRecorded` event; refuses unrecognized values."""
        ...

    def decode(self, payload: Mapping[str, object]) -> Measurement:
        """The measurement a payload describes; raises `MalformedMeasurement`."""
        ...

    def unreadable(self, payload: Mapping[str, object]) -> tuple[str, ...]:
        """The names of the readings `decode` leaves out of this payload."""
        ...
