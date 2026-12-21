# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `WorkHistoryCalculator` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.delivery_source_snapshot_interface import (
        DeliverySourceSnapshotInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.work_history_interface import (
        WorkHistoryInterface,
    )


@runtime_checkable
class WorkHistoryCalculatorInterface(Protocol):
    def calculate(self, snapshot: DeliverySourceSnapshotInterface) -> WorkHistoryInterface: ...
