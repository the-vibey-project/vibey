# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobStatements` offers: the job queue's statements; interfaces declare, they never consume.

Each returns a SQLAlchemy statement, typed `Any` here because an interface imports no third party.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime, timedelta

    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class JobStatementsInterface(Protocol):
    def insert_job(self, request: EnqueueRequest) -> Any:
        """Insert the job and return its row; a repeated key inserts and returns nothing."""
        ...

    def insert_dependency(self, job_id: UUID, depends_on: UUID) -> Any:
        """Record that a job waits on another, once."""
        ...

    def delete_dependencies(self, job_id: UUID, depends_on: Sequence[UUID]) -> Any: ...

    def notify_ready(self, project_id: UUID) -> Any:
        """Wake the workers; delivered at commit and folded within a transaction."""
        ...

    def by_key(self, project_id: UUID, key: str) -> Any: ...

    def id_by_key(self, project_id: UUID, key: str) -> Any: ...

    def replace_payload(self, job_id: UUID, payload: Mapping[str, object]) -> Any: ...

    def list_for_cycle(self, project_id: UUID, *, cycle: int, kind: str) -> Any: ...

    def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None
    ) -> Any: ...

    def depth(self, project_id: UUID) -> Any:
        """The project's jobs counted by state."""
        ...

    def get(self, job_id: UUID) -> Any: ...

    def claimable(self, job: Any) -> tuple[Any, ...]:
        """The conditions under which a job may be claimed."""
        ...

    def deps_unmet(self, job: Any) -> Any:
        """True while a job this one waits on has not succeeded."""
        ...

    def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> Any:
        """Lease the next claimable job, skipping rows another worker holds."""
        ...

    def claimable_projects(self) -> Any: ...

    def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> Any: ...

    def ack(self, job_id: UUID, *, owner: str) -> Any: ...

    def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> Any: ...

    def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> Any: ...

    def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> Any: ...

    def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> Any: ...

    def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> Any: ...

    def recover_leased(self, project_id: UUID | None) -> Any: ...

    def count_leased(self, project_id: UUID | None) -> Any: ...
