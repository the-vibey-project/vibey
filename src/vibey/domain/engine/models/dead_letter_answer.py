# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DeadLetterAnswer:
    """Someone dealt with a dead letter by requeueing it. A separate object, never an edit."""

    run_id: UUID
    answered_by: str
    answered_at: datetime
    requeued_request_id: UUID

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.test_run_record import TestRunRecord

        TestRunRecord._aware(self.answered_at, "answered_at")
