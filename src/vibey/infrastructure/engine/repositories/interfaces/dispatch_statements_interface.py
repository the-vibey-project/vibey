# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchStatements` offers: the signatures of its public methods; interfaces declare, they never consume.

A statement is SQLAlchemy's and a dispatch is a service's, so both are typed `Any`: an interface
imports no third party, and nothing outside `models/` or `contracts/`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class DispatchStatementsInterface(Protocol):
    def release_enqueued(self, job_id: UUID) -> Any: ...

    def release_dependents(self, acked_job_id: UUID) -> Any: ...

    def nack_redispatch(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> Any: ...

    def defer_redispatch(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> Any: ...

    def claim_dispatched(self, dispatch: Any, *, owner: str, lease: timedelta) -> Any: ...

    def snapshot(self, job_id: UUID) -> Any: ...

    def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> Any: ...

    def sweep_candidates(self, *, redispatch_after: timedelta, limit: int) -> Any: ...

    def sweep_first_dispatch(self, job_id: UUID) -> Any: ...

    def sweep_epoch(self) -> Any: ...

    def park_dead_letter(self, dispatch: Any) -> Any: ...

    def dead_letter_prompt(self, kind: str, delivery_limit: int) -> str: ...

    def dead_letter_gate(self, project_id: UUID, job_id: UUID, prompt: str) -> Any: ...

    def gate_raised(self, gate_id: UUID) -> Any: ...
