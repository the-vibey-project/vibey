# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.delivery_source_snapshot_interface import (
        DeliverySourceSnapshotInterface,
    )


@runtime_checkable
class DeliverySourceReaderInterface(Protocol):
    def read(
        self, repository: str, *, root: Path, limit: int = ...
    ) -> DeliverySourceSnapshotInterface:
        """Read forge and local history, retaining source problems as data."""
        ...
