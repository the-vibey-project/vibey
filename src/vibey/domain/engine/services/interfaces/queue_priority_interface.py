# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QueuePriority` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.bump_planner_interface import BumpPlannerInterface
    from vibey.domain.engine.services.interfaces.claim_order_interface import ClaimOrderInterface
    from vibey.domain.engine.services.interfaces.unbump_planner_interface import (
        UnbumpPlannerInterface,
    )


@runtime_checkable
class QueuePriorityInterface(Protocol):
    @classmethod
    def claim_order(cls) -> ClaimOrderInterface: ...

    @classmethod
    def bump_planner(cls) -> BumpPlannerInterface: ...

    @classmethod
    def unbump_planner(cls) -> UnbumpPlannerInterface: ...
