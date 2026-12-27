# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for reading one `job` row.

Mirrors `vibey/infrastructure/db/job_repository.py` (ADR-0016). Interfaces declare;
they never consume. The driver and DTO types are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord


@runtime_checkable
class JobRowMapperInterface(Protocol):
    """Maps one row of the `job` table to a `JobRecord`."""

    def state(self, raw: str) -> Any:
        """One stored `job.state`. The lenient reading keeps a state this vibey does
        not know as its stored text (vibey#287); the strict reading raises."""
        ...

    def phase(self, raw: str) -> Any:
        """One stored `job.phase`, lenient or strict as `state` is."""
        ...

    def to_record(self, row: Any) -> JobRecord:
        """Every column, typed; `phase` and `state` read as the mapper was built to."""
        ...
