# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.services.conflict import Conflict
from vibey.domain.engine.services.snapshot import Snapshot


@dataclass(frozen=True)
class MergeOutcome:
    """The merged snapshot, and every conflict. With any conflict, nothing is applied."""

    merged: Snapshot
    conflicts: tuple[Conflict, ...] = ()
