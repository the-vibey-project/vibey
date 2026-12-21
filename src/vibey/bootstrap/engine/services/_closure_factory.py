# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface
from vibey.bootstrap.engine.services.interfaces.closure_factory_interface import (
    ClosureFactoryInterface,
)


@dataclass(frozen=True, slots=True)
class _ClosureFactory(ClosureFactoryInterface):
    """JobHandlerFactory over a construction closure. The closures are
    defined inside build_full_worker, the only place allowed to see every
    concrete class -- keeping per-job construction (and per-job engine
    selection) in the composition root."""

    build: Callable[[JobRecord], Awaitable[JobHandlerInterface]]

    async def create(self, job: JobRecord) -> JobHandlerInterface:
        return await self.build(job)
