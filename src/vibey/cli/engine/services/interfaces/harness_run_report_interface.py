# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for what `vibey test run` prints and exits with. Declares only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.test_run_result import TestRunResult


@runtime_checkable
class HarnessRunReportInterface(Protocol):
    def render(
        self, result: TestRunResult, *, announcement: str | None, full_log: str | None = ...
    ) -> str:
        """The text for one answer; `full_log` replaces the output tail."""
        ...

    def exit_code(self, result: TestRunResult) -> int:
        """75 to try again, 3 for a dead letter, else the run's own verdict."""
        ...
