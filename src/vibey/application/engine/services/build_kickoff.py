# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.interfaces.build_kickoff_interface import (
    BuildKickoffInterface,
)
from vibey.application.engine.services.interfaces.job_repository_interface import (
    JobRepositoryInterface,
)
from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.job import Job


class BuildKickoff(BuildKickoffInterface):
    """Shared BUILD-entry trigger, used by both acceptance services once a
    project lands in Phase.BUILD (DESIGN -> BUILD directly, or VISUAL_DESIGN ->
    BUILD after the visual plan is settled)."""

    @staticmethod
    async def enqueue_build_decompose(
        jobs: JobRepositoryInterface,
        project: ProjectRecord,
        direct: DirectBuild | None = None,
    ) -> None:
        await jobs.enqueue(BuildKickoff.build_decompose_request(project, direct))

    @staticmethod
    def build_decompose_request(
        project: ProjectRecord, direct: DirectBuild | None = None
    ) -> EnqueueRequest:
        return EnqueueRequest(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=Phase.BUILD,
            kind="build.decompose",
            idempotency_key=Job.idempotency_key(
                project.project_id, project.cycle, "build.decompose", "entry"
            ),
            requirement={"effort": Effort.STANDARD.name.lower()},
            payload={} if direct is None else {DirectBuild.PAYLOAD_KEY: direct.to_payload()},
        )
