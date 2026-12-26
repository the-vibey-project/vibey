# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What `vibey test run` prints and exits with (sub-doctrine 8.e, issue #462)."""

from __future__ import annotations

from typing import Final

from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.interfaces.harness_run_report_interface import (
    HarnessRunReportInterface,
)
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult


class HarnessRunReport(HarnessRunReportInterface):
    EXIT_TRY_AGAIN: Final = 75

    def render(
        self, result: TestRunResult, *, announcement: str | None, full_log: str | None = None
    ) -> str:
        word = "flaky" if result.flaky else result.status.value.replace("_", " ")
        key = result.key[:12] if result.key else "-"
        lines = [
            f"vibey test-harness: backend={result.backend} run={result.run_id or '-'} "
            f"key={key} {word}"
        ]
        if announcement:
            lines.append(announcement)
        output = full_log if full_log is not None else result.output_tail
        if output:
            lines.append(output.rstrip("\n"))
        for gate in result.gate_reports:
            verdict = "passed" if gate.passed else f"FAILED (exit {gate.exit_code})"
            lines.append(f"gate {gate.include} >= {gate.fail_under}%: {verdict}")
            if gate.output:
                lines.append(gate.output.rstrip("\n"))
        if result.detail:
            lines.append(result.detail)
        if self._dead_lettered(result):
            reason = result.outcome.value if result.outcome else result.status.value
            lines.append(
                f'dead-lettered: {reason} — see "vibey test dead-letters"; requeue with '
                f'"vibey test requeue {result.run_id}"'
            )
        if result.status is AnswerStatus.REUSED and result.recorded_at is not None:
            lines.append(
                f"(recorded {result.recorded_at.isoformat()}; add --fresh to run it again)"
            )
        return "\n".join(lines)

    def exit_code(self, result: TestRunResult) -> int:
        if result.status in (AnswerStatus.SATURATED, AnswerStatus.STILL_RUNNING):
            return self.EXIT_TRY_AGAIN
        if self._dead_lettered(result):
            return Errors.EXIT_BLOCKED
        if result.outcome is TestOutcome.PASSED:
            return 0
        if result.outcome is TestOutcome.FAILED:
            return result.exit_code or 1
        return 1

    def _dead_lettered(self, result: TestRunResult) -> bool:
        if result.status is AnswerStatus.PARKED:
            return True
        return result.outcome is not None and result.outcome.is_dead_letter()
