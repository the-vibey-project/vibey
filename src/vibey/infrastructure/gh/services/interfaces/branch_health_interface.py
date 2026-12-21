# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.branch_health_verdict import BranchHealthVerdict


@runtime_checkable
class BranchHealthInterface(Protocol):
    """Reads one completed CI run on a permanent branch and keeps its alert current."""

    def judge(
        self, jobs: Sequence[Mapping[str, Any]], watched: Sequence[str], run_conclusion: str
    ) -> tuple[str, tuple[str, ...]]:
        """(`red`, `green` or `unknown`; the watched jobs that failed), from the run's jobs."""
        ...

    def report(self, run_id: int) -> BranchHealthVerdict:
        """Judge the run and open, update or close the branch's one tracking issue."""
        ...
