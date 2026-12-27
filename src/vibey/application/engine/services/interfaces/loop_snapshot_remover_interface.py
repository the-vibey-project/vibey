# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.prune_report import PruneReport


@runtime_checkable
class LoopSnapshotRemoverInterface(Protocol):
    def prune(self, snapshots: Path, *, older_than_seconds: float) -> PruneReport:
        """Removes each `run-*` folder directly in `snapshots` with no change at its top (the
        folder or any entry directly in it) for more than `older_than_seconds`. A `run-*` entry
        that is a symlink or not a folder, a `snapshots` that is itself a symlink, and a folder
        that cannot be listed are named in `refused` and never followed or removed; nothing else
        is touched. No folder is nothing to do. Raises `ValueError` for a
        negative age."""
        ...

    def remove(self, folder: Path, snapshots: Path) -> bool:
        """Removes `folder` when it is a `run-*` folder directly in `snapshots` (compared by where
        each really is), and says whether it did. A `folder` that is a symlink, a file, missing,
        outside `snapshots` or not named `run-*`, a `snapshots` that is itself a symlink, and a
        folder that cannot be removed are all refused with `False`: nothing is ever followed,
        and nothing else is touched."""
        ...
