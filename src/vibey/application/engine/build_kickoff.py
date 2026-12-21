# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Shared BUILD-entry trigger, used by both acceptance services once a
project lands in Phase.BUILD (DESIGN -> BUILD directly, or VISUAL_DESIGN ->
BUILD after the visual plan is settled)."""

from vibey.application.engine.dto import EnqueueRequest, ProjectRecord
from vibey.application.engine.ports import JobRepository
from vibey.domain.engine.effort import Effort
from vibey.domain.engine.job import idempotency_key
from vibey.domain.engine.phase import Phase


async def enqueue_build_decompose(jobs: JobRepository, project: ProjectRecord) -> None:
    await jobs.enqueue(
        EnqueueRequest(
            project_id=project.project_id,
            cycle=project.cycle,
            phase=Phase.BUILD,
            kind="build.decompose",
            idempotency_key=idempotency_key(
                project.project_id, project.cycle, "build.decompose", "entry"
            ),
            requirement={"effort": Effort.STANDARD.name.lower()},
        )
    )
