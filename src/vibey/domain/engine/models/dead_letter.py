# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from typing import Self
from uuid import UUID

from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.test_run_record import TestRunRecord


@dataclass(frozen=True, slots=True)
class DeadLetter:
    """A run that could not give an answer, with its evidence. Names of variables, never values."""

    run_id: UUID
    request_id: UUID
    cwd: str
    selection: TestSelection
    env_names: tuple[str, ...]
    requester: str
    outcome: TestOutcome
    reason: str
    record: TestRunRecord | None
    dead_lettered_at: datetime

    def __post_init__(self) -> None:
        if not self.outcome.is_dead_letter():
            raise ValueError(f"{self.outcome.value} is not a dead-letter outcome")
        if not self.reason:
            raise ValueError("reason must not be empty")
        TestRunRecord._aware(self.dead_lettered_at, "dead_lettered_at")

    @classmethod
    def from_request(
        cls,
        request: TestRunRequest,
        *,
        run_id: UUID,
        outcome: TestOutcome,
        reason: str,
        record: TestRunRecord | None,
        at: datetime,
    ) -> Self:
        return cls(
            run_id=run_id,
            request_id=request.request_id,
            cwd=request.cwd,
            selection=request.selection,
            env_names=tuple(name for name, _ in request.env),
            requester=request.requester,
            outcome=outcome,
            reason=reason,
            record=record,
            dead_lettered_at=at,
        )
