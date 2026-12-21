# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `QueueSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.cli.engine.services.interfaces.queue_command_interface import QueueCommandInterface
    from vibey.cli.engine.services.interfaces.queue_presenter_interface import (
        QueuePresenterInterface,
    )


@runtime_checkable
class QueueSupportInterface(Protocol):
    @classmethod
    def queue_presenter(cls) -> QueuePresenterInterface: ...

    @classmethod
    def queue_instance(cls) -> QueueCommandInterface: ...

    @staticmethod
    def queue(ctx: Any) -> None:
        """See the job queue in claim order, and move a job to the front of it."""
        ...

    @staticmethod
    def queue_bump(
        job_id: UUID, project_id: Any = ..., source: Any = ..., as_json: Any = ...
    ) -> None:
        """Run a job next: after whatever is running, ahead of all un-bumped work, behind anything bumped before it. Its unfinished dependencies move forward with it."""
        ...

    @staticmethod
    def queue_unbump(
        job_id: UUID, project_id: Any = ..., source: Any = ..., as_json: Any = ...
    ) -> None:
        """Take a job out of the lane, with every pulled-in dependency no remaining named job needs. Refused while another named job depends on this one."""
        ...

    @staticmethod
    def queue_list(project_id: UUID | None = ..., as_json: Any = ...) -> None:
        """Show every unfinished job: running work first, then waiting work in claim order."""
        ...

    @staticmethod
    def queue_reap(project_id: Any = ..., dry_run: bool = ..., as_json: Any = ...) -> None:
        """Reap stuck work once: expired leases, ready work nobody takes, and -- with a broker configured -- its queues and dead letters. Exits 1 if a source could not be read."""
        ...
