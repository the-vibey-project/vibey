# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DispatchStatements` offers: the signatures of its public methods; interfaces declare, they never consume.

Each returns a SQLAlchemy statement, typed `Any` here because an interface imports no third party.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class DispatchStatementsInterface(Protocol):
    def release_enqueued(self, job_id: UUID) -> Any: ...

    def release_dependents(self, acked_job_id: UUID) -> Any: ...

    def claim_dispatched(self, dispatch: Any, *, owner: str, lease: timedelta) -> Any: ...

    def snapshot(self, job_id: UUID) -> Any: ...

    def mark_dispatched(self, job_id: UUID, dispatch_seq: int) -> Any: ...
