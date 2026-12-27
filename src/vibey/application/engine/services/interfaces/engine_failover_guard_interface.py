# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.failover_restriction import FailoverRestriction


@runtime_checkable
class EngineFailoverGuardInterface(Protocol):
    async def restriction(self, project_id: UUID) -> FailoverRestriction | None:
        """What selection must honour for this project, or None when no failover is active
        (or failover is switched off)."""
        ...
