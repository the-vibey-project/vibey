# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchStatements` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy import Select, Update
    from sqlalchemy.sql.dml import ReturningUpdate

    from vibey.domain.engine.services.job_dispatch import JobDispatch


@runtime_checkable
class DispatchStatementsInterface(Protocol):
    def release_enqueued(self, job_id: UUID) -> ReturningUpdate[Any]: ...

    def release_dependents(self, acked_job_id: UUID) -> ReturningUpdate[Any]: ...

    def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> ReturningUpdate[Any]: ...

    def snapshot(self, job_id: UUID) -> Select[Any]: ...

    def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> Update: ...
