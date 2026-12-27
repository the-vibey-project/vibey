# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ReviewDeploymentChoiceHandler` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.ledger_event import LedgerEvent


@runtime_checkable
class ReviewDeploymentChoiceHandlerInterface(Protocol):
    @staticmethod
    def can_enqueue_deployment_design(events: Sequence[LedgerEvent]) -> bool:
        """Evaluates DEPLOY_DESIGN guard: only explicit DeploymentOptedIn allows enqueueing Phase 4 deployment jobs."""
        ...

    async def handle(self, job: JobRecord) -> Any: ...
