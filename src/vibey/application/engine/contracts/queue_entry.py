# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.application.engine.contracts.job_record import JobRecord


@dataclass(frozen=True, slots=True)
class QueueEntry:
    """One job as `vibey queue list` shows it: the row, and the dependencies it
    still waits on (not yet succeeded), which the claim will not jump."""

    job: JobRecord
    waiting_on: tuple[UUID, ...] = ()
