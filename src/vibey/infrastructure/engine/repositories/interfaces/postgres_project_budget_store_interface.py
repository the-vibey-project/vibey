# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PostgresProjectBudgetStore` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.cap_change_outcome import CapChangeOutcome
    from vibey.domain.engine.contracts.cap_request import CapRequest


@runtime_checkable
class PostgresProjectBudgetStoreInterface(Protocol):
    async def apply(
        self, project_id: UUID, request: CapRequest, *, by: str, account: str, at: datetime
    ) -> CapChangeOutcome: ...
