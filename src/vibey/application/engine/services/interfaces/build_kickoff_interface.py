# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `BuildKickoff` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.application.engine.contracts.project_record import ProjectRecord
    from vibey.application.engine.services.interfaces.job_repository_interface import (
        JobRepositoryInterface,
    )
    from vibey.domain.engine.models.direct_build import DirectBuild


@runtime_checkable
class BuildKickoffInterface(Protocol):
    @staticmethod
    async def enqueue_build_decompose(
        jobs: JobRepositoryInterface,
        project: ProjectRecord,
        direct: DirectBuild | None = None,
    ) -> None: ...

    @staticmethod
    def build_decompose_request(
        project: ProjectRecord, direct: DirectBuild | None = None
    ) -> EnqueueRequest: ...
