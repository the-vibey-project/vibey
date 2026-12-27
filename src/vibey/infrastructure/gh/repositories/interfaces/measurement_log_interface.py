# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `MeasurementLog` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class MeasurementLogInterface(Protocol):
    def append(self, payload: Mapping[str, object], path: Path) -> int:
        """Add one `vibey.measurement/1` payload; return its seq. Idempotent by id."""
        ...

    def read(self, path: Path) -> tuple[Mapping[str, object], ...]:
        """Every record in order with the chain verified; raises `ValueError` if broken."""
        ...
