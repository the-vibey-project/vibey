# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar
from uuid import UUID

from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.gate_report import GateReport
from vibey.domain.engine.models.test_outcome import TestOutcome


@dataclass(frozen=True, slots=True)
class TestRunResult:
    """The answer to a request."""

    __test__: ClassVar[bool] = False

    request_id: UUID
    status: AnswerStatus
    backend: str
    run_id: UUID | None
    key: str | None
    outcome: TestOutcome | None
    exit_code: int | None
    flaky: bool
    flaky_runs: tuple[str, ...]
    recorded_at: datetime | None
    tested_tree: str | None
    output_tail: str
    gate_reports: tuple[GateReport, ...]
    detail: str
    log_path: str | None

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        if not self.backend:
            raise ValueError("backend must not be empty")
        if self.recorded_at is not None:
            TestHarnessProtocol._aware(self.recorded_at, "recorded_at")
        answered = self.status in (AnswerStatus.EXECUTED, AnswerStatus.REUSED)
        if answered and (self.run_id is None or self.key is None or self.outcome is None):
            raise ValueError(f"{self.status.value} needs run_id, key and outcome")
        if self.status is AnswerStatus.PARKED and self.run_id is None:
            raise ValueError("parked needs run_id")
        unfinished = self.status in (AnswerStatus.SATURATED, AnswerStatus.STILL_RUNNING)
        if unfinished and self.outcome is not None:
            raise ValueError(f"{self.status.value} has no outcome")
