# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DependencyWait` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.defer import Defer


@runtime_checkable
class DependencyWaitInterface(Protocol):
    async def deferral(self, job: JobRecord) -> Defer | None:
        """A Defer (not a failure, not an attempt) while a dependency is unintegrated."""
        ...
