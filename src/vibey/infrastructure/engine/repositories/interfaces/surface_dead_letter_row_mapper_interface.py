# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceDeadLetterRowMapper` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.surface_dead_letter_record import (
        SurfaceDeadLetterRecord,
    )


@runtime_checkable
class SurfaceDeadLetterRowMapperInterface(Protocol):
    def request(self, raw: object) -> dict[str, Any]:
        """The stored request as a mapping."""
        ...

    def to_record(self, row: Mapping[str, Any]) -> SurfaceDeadLetterRecord:
        """One `surface_dead_letter` row as a record."""
        ...
