# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.job_handler_interface import JobHandlerInterface

if TYPE_CHECKING:
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.application.engine.models.queue import Queue


@runtime_checkable
class BusDeadLetterHandlerInterface(JobHandlerInterface, Protocol):
    """Settles a parked `bus.dead_letter` job by its gate's answer."""

    async def handle(self, job: JobRecord) -> Queue.Outcome: ...
