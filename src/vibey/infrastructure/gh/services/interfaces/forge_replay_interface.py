# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for restoring a snapshot into a forge (#1575)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.replay_plan import ReplayPlan
    from vibey.infrastructure.gh.models.replay_report import ReplayReport


@runtime_checkable
class ForgeReplayInterface(Protocol):
    def plan(self, source: SnapshotStoreInterface, forge: str, repository: str) -> ReplayPlan:
        """What a replay of `source` would write. Reads the snapshot and nothing else."""
        ...

    def replay(self, plan: ReplayPlan) -> ReplayReport:
        """Write `plan` into the target, reusing whatever an earlier run already restored."""
        ...
