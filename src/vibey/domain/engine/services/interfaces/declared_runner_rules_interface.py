# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a project's declared runner asks of a plan and of the engine that builds it."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from vibey.domain.engine.models.declared_runner import DeclaredRunner
    from vibey.domain.engine.models.work_item import WorkItem


class DeclaredRunnerRulesInterface(Protocol):
    def plan_rule(self, runner: DeclaredRunner) -> str:
        """The rule the decomposer is told in place of the default one."""
        ...

    def runner_for(self, declared: DeclaredRunner, command: str) -> DeclaredRunner:
        """The runner a command belongs to; the default one when none matches."""
        ...

    def house_rule(self, runner: DeclaredRunner) -> str:
        """The verification rule a BUILD session is told in place of the default one."""
        ...

    def problem(self, runner: DeclaredRunner, words: list[str]) -> str | None:
        """What is wrong with one command's words, or None."""
        ...

    def violations(self, runner: DeclaredRunner, items: Sequence[WorkItem]) -> tuple[str, ...]:
        """Where a plan's verification commands ignore the declaration."""
        ...
