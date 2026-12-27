# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The contract for comparing a re-capture with its source (#1575)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.replay_plan import ReplayPlan
    from vibey.infrastructure.gh.models.replay_report import ReplayReport
    from vibey.infrastructure.gh.models.round_trip_difference import RoundTripDifference


@runtime_checkable
class RoundTripComparisonInterface(Protocol):
    def compare(
        self, plan: ReplayPlan, report: ReplayReport, target: SnapshotStoreInterface
    ) -> tuple[RoundTripDifference, ...]:
        """Every difference between what was planned and what the target's capture holds."""
        ...
