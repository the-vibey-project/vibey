# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The run result store seam. Interfaces declare; they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from pathlib import Path
    from uuid import UUID

    from vibey.domain.engine.models.run_result import RunResult


@runtime_checkable
class RunResultStoreInterface(Protocol):
    """A run's result, kept where a redelivered request can be answered from it."""

    def path(self, cwd: str, run_id: UUID) -> Path:
        """Where the result of `run_id` run in `cwd` is kept."""
        ...

    def write(self, cwd: str, result: RunResult) -> None:
        """Persist `result` whole, or not at all."""
        ...

    def read(self, cwd: str, run_id: UUID) -> RunResult | None:
        """The persisted result of `run_id`, or None when there is no readable one."""
        ...
