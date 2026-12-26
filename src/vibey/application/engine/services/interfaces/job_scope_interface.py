# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class JobScopeInterface(Protocol):
    def current(self) -> JobRecord | None:
        """The job bound in this context, or None outside one."""
        ...

    def bound(self, job: JobRecord) -> AbstractContextManager[JobRecord]:
        """Binds `job` for the block, restoring what was bound before on the way out."""
        ...
