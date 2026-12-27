# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchStatements` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy import Select, Update
    from sqlalchemy.sql.dml import ReturningInsert, ReturningUpdate

    from vibey.domain.engine.services.job_dispatch import JobDispatch


@runtime_checkable
class DispatchStatementsInterface(Protocol):
    def release_enqueued(self, job_id: UUID) -> ReturningUpdate[Any]: ...

    def release_dependents(self, acked_job_id: UUID) -> ReturningUpdate[Any]: ...

    def nack_redispatch(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object]
    ) -> ReturningUpdate[Any]: ...

    def defer_redispatch(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
    ) -> ReturningUpdate[Any]: ...

    def claim_dispatched(
        self, dispatch: JobDispatch, *, owner: str, lease: timedelta
    ) -> ReturningUpdate[Any]: ...

    def snapshot(self, job_id: UUID) -> Select[Any]: ...

    def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> Update: ...

    def sweep_candidates(self, *, redispatch_after: timedelta, limit: int) -> Select[Any]: ...

    def sweep_first_dispatch(self, job_id: UUID) -> Update: ...

    def sweep_epoch(self) -> Select[Any]: ...

    def park_dead_letter(self, dispatch: JobDispatch) -> ReturningUpdate[Any]: ...

    def dead_letter_prompt(self, kind: str, delivery_limit: int) -> str: ...

    def dead_letter_gate(
        self, project_id: UUID, job_id: UUID, prompt: str
    ) -> ReturningInsert[Any]: ...

    def gate_raised(self, gate_id: UUID) -> Select[Any]: ...
