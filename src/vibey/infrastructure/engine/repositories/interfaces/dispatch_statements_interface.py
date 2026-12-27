# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchStatements` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy.sql.dml import ReturningUpdate


@runtime_checkable
class DispatchStatementsInterface(Protocol):
    def release_enqueued(self, job_id: UUID) -> ReturningUpdate[Any]: ...

    def release_dependents(self, acked_job_id: UUID) -> ReturningUpdate[Any]: ...
