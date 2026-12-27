# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.models.defer import Defer
from vibey.application.engine.models.queue import Queue
from vibey.application.engine.services.interfaces.deferring_handler_interface import (
    DeferringHandlerInterface,
)


class DeferringHandler(DeferringHandlerInterface):
    """A handler that does nothing but defer: the job's turn, without an engine."""

    def __init__(self, deferral: Defer) -> None:
        self._deferral = deferral

    async def handle(self, job: JobRecord) -> Queue.Outcome:
        del job
        return self._deferral
