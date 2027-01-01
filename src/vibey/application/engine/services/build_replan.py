# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Sending a BUILD plan back to be made again."""

from dataclasses import replace

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.build_replan_interface import (
    BuildReplanInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.application.engine.services.interfaces.project_config_store_interface import (
    ProjectConfigStoreInterface,
)
from vibey.domain.engine.models.constraint import Constraint
from vibey.domain.engine.models.constraint_kind import ConstraintKind


class BuildReplan(BuildReplanInterface):
    def __init__(
        self, *, store: ProjectConfigStoreInterface, specs: DesignSpecRepositoryInterface
    ) -> None:
        self._store = store
        self._specs = specs

    async def replan(self, job: JobRecord, *, notes: str, by: str) -> tuple[str, ...]:
        spec = await self._specs.load(job.project_id, job.cycle)
        if spec is None:
            return ("this cycle has no accepted design spec to plan again from",)
        if notes:
            note = Constraint(f"The last plan was sent back: {notes}", ConstraintKind.HARD)
            spec = replace(spec, constraints=(*spec.constraints, note))
        # A file, so it cannot join the store's transaction. Writing it first is safe:
        # nothing reads the next cycle's spec until that cycle's plan is queued.
        await self._specs.save(job.project_id, job.cycle + 1, spec)
        return await self._store.plan_again(
            job.project_id, cycle=job.cycle, keep_job_id=job.id, notes=notes, by=by
        )
