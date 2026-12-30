# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An enqueue a caller runs inside its own transaction."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class JobEnqueueOnConnectionInterface(Protocol):
    async def enqueue_on(self, conn: Any, request: EnqueueRequest) -> JobRecord:
        """Enqueue on `conn`; it commits or rolls back with the caller's work."""
        ...
