# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.row_change import RowChange
from vibey.domain.engine.services.interfaces.snapshot_diff_interface import SnapshotDiffInterface


@dataclass(frozen=True)
class SnapshotDiff(SnapshotDiffInterface):
    """What changes one snapshot into another, parents first."""

    changes: tuple[RowChange, ...] = ()

    @property
    def empty(self) -> bool:
        return not self.changes

    def count(self) -> int:
        return len(self.changes)
