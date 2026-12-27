# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `TestRunRecord` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.gate_report import GateReport
    from vibey.domain.engine.models.machine_load import MachineLoad
    from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
    from vibey.domain.engine.models.test_outcome import TestOutcome
    from vibey.domain.engine.services.interfaces.test_run_record_codec_interface import (
        TestRunRecordCodecInterface,
    )


@runtime_checkable
class TestRunRecordInterface(Protocol):
    def finish(
        self,
        *,
        outcome: TestOutcome,
        exit_code: int | None,
        timed_out: bool,
        tree_after: str | None,
        finished_at: datetime,
        duration_seconds: float | None,
        load_after: MachineLoad | None,
        output_tail: str,
        gate_reports: tuple[GateReport, ...],
        detail: str,
        coverage_data: str | None,
    ) -> TestRunRecordInterface:
        """The finished copy. Reusable only if the run gave an answer on the tree it started on."""
        ...

    def as_attempt(self, *, answered: bool = ...) -> RecordedAttempt:
        """The record as the reuse policy sees it."""
        ...

    @classmethod
    def test_run_record_codec(cls) -> TestRunRecordCodecInterface: ...
