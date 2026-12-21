# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BuildDependencyWait` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.services.interfaces.job_repository_interface import (
        JobRepositoryInterface,
    )


@runtime_checkable
class BuildDependencyWaitInterface(Protocol):
    @staticmethod
    async def unintegrated_dependencies(
        jobs: JobRepositoryInterface, job: JobRecord
    ) -> tuple[str, ...]:
        """The items this one builds on that no succeeded `build.integrate` job covers yet."""
        ...
