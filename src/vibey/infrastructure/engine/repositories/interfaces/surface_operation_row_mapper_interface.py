# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `SurfaceOperationRowMapper` offers; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.surface_operation_record import (
        SurfaceOperationRecord,
    )


@runtime_checkable
class SurfaceOperationRowMapperInterface(Protocol):
    def result(self, raw: object) -> object:
        """The value a finished operation produced, unwrapped from its column."""
        ...

    def to_record(self, row: Mapping[str, Any]) -> SurfaceOperationRecord:
        """One `surface_operation` row as a record."""
        ...
