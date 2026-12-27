# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Routes claimed jobs to kind-specific application handlers.

Two registries: `handlers` for kinds whose collaborators are worker-lifetime
(design/visual/review/deploy), and `factories` for kinds that need a fresh
handler per job (BUILD kinds: worktree/integration managers are bound to
`job.cycle`, and engine selection happens per attempt). A factory that raises
propagates into WorkerLoop.run_once's try block, where CapacityDeferred
becomes Defer and anything else a VIBEY-class Failure -- exactly the settle
semantics a failed construction should get.
"""

from __future__ import annotations

from collections.abc import Mapping

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.failure import Failure
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.services.interfaces.job_dispatcher_interface import (
    JobDispatcherInterface,
)
from vibey.application.engine.services.interfaces.job_handler_factory_interface import (
    JobHandlerFactoryInterface,
)
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.domain.engine.models.failure_class import FailureClass


class JobDispatcher(JobDispatcherInterface):
    _NO_FACTORIES: Mapping[str, JobHandlerFactoryInterface] = {}

    def __init__(
        self,
        handlers: Mapping[str, JobHandlerInterface],
        factories: Mapping[str, JobHandlerFactoryInterface] | None = None,
    ) -> None:
        self._handlers = handlers
        self._factories = factories if factories is not None else JobDispatcher._NO_FACTORIES

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        handler = self._handlers.get(job.kind)
        if handler is None:
            factory = self._factories.get(job.kind)
            if factory is None:
                return Failure(FailureClass.VIBEY, f"no handler registered for {job.kind!r}")
            handler = await factory.create(job)
        return await handler.handle(job)
