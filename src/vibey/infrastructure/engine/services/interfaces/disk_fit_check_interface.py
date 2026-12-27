# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for refusing a write that will not fit. Interfaces declare; they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.disk_fit import DiskFit


@runtime_checkable
class DiskFitCheckInterface(Protocol):
    def check(self, required_bytes: int, target: Path) -> DiskFit:
        """Say whether `required_bytes` fit at `target`, without writing anything."""
        ...

    def require(self, required_bytes: int, target: Path) -> DiskFit:
        """The same, raising `InsufficientDiskError` when they do not."""
        ...
