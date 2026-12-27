# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.interfaces.design_spec_handler_interface import (
    DesignSpecHandlerInterface,
)
from vibey.application.engine.services.interfaces.design_spec_repository_interface import (
    DesignSpecRepositoryInterface,
)
from vibey.domain.engine.models.failure_class import FailureClass


class DesignSpecHandler(DesignSpecHandlerInterface):
    def __init__(self, *, specs: DesignSpecRepositoryInterface) -> None:
        self._specs = specs

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        if job.kind != "design.spec":
            return Failure(FailureClass.VIBEY, "expected design.spec job")
        spec = await self._specs.load(job.project_id, job.cycle)
        if spec is None:
            return Failure(FailureClass.WORK, "no synthesized design spec exists")
        await self._specs.publish(job.project_id, job.cycle, spec)
        return Success({"acceptance_criteria": len(spec.criteria)})
