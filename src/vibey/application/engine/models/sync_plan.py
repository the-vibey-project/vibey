# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.merge_outcome import MergeOutcome
from vibey.domain.engine.models.remote_head import RemoteHead
from vibey.domain.engine.services.snapshot import Snapshot
from vibey.domain.engine.services.snapshot_diff import SnapshotDiff


@dataclass(frozen=True)
class SyncPlan:
    """One read of both ends, and what merging them comes to."""

    head: RemoteHead | None
    theirs: Snapshot | None
    outcome: MergeOutcome
    local: SnapshotDiff
    push: bool
