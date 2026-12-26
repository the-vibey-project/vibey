# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobStatements` offers: the job queue's statements; interfaces declare, they never consume.

Each returns a SQLAlchemy statement, typed `Any` here because an interface imports no third party.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class JobStatementsInterface(Protocol):
    def insert_job(self, request: EnqueueRequest) -> Any:
        """Insert the job and return its row; a repeated key inserts and returns nothing."""
        ...

    def insert_dependency(self, job_id: UUID, depends_on: UUID) -> Any:
        """Record that a job waits on another, once."""
        ...

    def notify_ready(self, project_id: UUID) -> Any:
        """Wake the workers; delivered at commit and folded within a transaction."""
        ...

    def by_key(self, project_id: UUID, key: str) -> Any: ...

    def id_by_key(self, project_id: UUID, key: str) -> Any: ...

    def list_for_cycle(self, project_id: UUID, *, cycle: int, kind: str) -> Any: ...

    def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None
    ) -> Any: ...

    def depth(self, project_id: UUID) -> Any:
        """The project's jobs counted by state."""
        ...

    def get(self, job_id: UUID) -> Any: ...
