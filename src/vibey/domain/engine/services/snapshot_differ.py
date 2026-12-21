# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence

from vibey.domain.engine.models.row_change import RowChange
from vibey.domain.engine.services.interfaces.snapshot_differ_interface import (
    SnapshotDifferInterface,
)
from vibey.domain.engine.services.snapshot import Snapshot
from vibey.domain.engine.services.snapshot_diff import SnapshotDiff
from vibey.domain.engine.services.state_sync_support import StateSyncSupport
from vibey.domain.engine.services.table_spec import TableSpec


class SnapshotDiffer(SnapshotDifferInterface):
    """Declared by `interfaces/state_sync_interface.py::SnapshotDifferInterface`."""

    def __init__(self, specs: Sequence[TableSpec] = StateSyncSupport.TABLES) -> None:
        self._specs = tuple(specs)

    def diff(self, before: Snapshot, after: Snapshot) -> SnapshotDiff:
        changes: list[RowChange] = []
        for spec in self._specs:
            old, new = before.rows(spec.name), after.rows(spec.name)
            for key in sorted(set(old) | set(new)):
                if old.get(key) != new.get(key):
                    changes.append(RowChange(spec.name, key, old.get(key), new.get(key)))
        return SnapshotDiff(tuple(changes))
