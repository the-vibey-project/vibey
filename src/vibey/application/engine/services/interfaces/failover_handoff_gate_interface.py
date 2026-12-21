# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.engine_failover_decision import EngineFailoverDecision
    from vibey.application.engine.models.handoff_materials import HandoffMaterials


@runtime_checkable
class FailoverHandoffGateInterface(Protocol):
    async def materials(self, project_id: UUID) -> HandoffMaterials:
        """The project's whole ledger as it stands, a brief producer over it, the range
        reference and the budget snapshot the no-loss gate checks them against."""
        ...

    async def run(
        self,
        project_id: UUID,
        call: Callable[[HandoffMaterials], Awaitable[EngineFailoverDecision]],
    ) -> EngineFailoverDecision:
        """`call` with fresh materials; a `parked` decision reached while the ledger was
        still moving (a gate checks a range that was already stale) is retried a bounded
        number of times with materials read again, so a race is never reported as a gate
        that needs a person."""
        ...
