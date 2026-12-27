# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `JobRepositorySupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.interfaces.job_row_mapper_interface import (
        JobRowMapperInterface,
    )


@runtime_checkable
class JobRepositorySupportInterface(Protocol):
    @classmethod
    def job_rows(cls) -> JobRowMapperInterface: ...

    @classmethod
    def strict_job_rows(cls) -> JobRowMapperInterface: ...
