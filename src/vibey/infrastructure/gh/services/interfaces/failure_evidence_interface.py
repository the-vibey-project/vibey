# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.failing_test import FailingTest
    from vibey.infrastructure.gh.models.reproduction import Reproduction
    from vibey.infrastructure.gh.models.step_failure import StepFailure


@runtime_checkable
class FailureEvidenceInterface(Protocol):
    """Reads the evidence a red job carries: its failed step, test and reproduction."""

    def failed_steps(self, job: Mapping[str, Any]) -> tuple[StepFailure, ...]:
        """The job's failed steps, in order; empty when the forge reported no steps."""
        ...

    def first_failing_test(
        self, log: str, pattern: str, truncated: bool = ...
    ) -> FailingTest | None:
        """The first line of `log` matching `pattern`, or None; no line number if truncated."""
        ...

    def first_error_line(self, log: str, truncated: bool = ...) -> int | None:
        """The 1-based line of the first `##[error]` annotation, or None."""
        ...

    def reproduction(
        self, check: str, step: str | None, test_id: str | None, mapping: Sequence[tuple[str, str]]
    ) -> Reproduction:
        """The declared command for `check :: step`, else for `check`, with `{test}` filled."""
        ...
