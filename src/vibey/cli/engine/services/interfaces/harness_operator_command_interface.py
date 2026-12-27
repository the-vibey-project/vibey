# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts of `vibey test status`, `dead-letters` and `requeue`. Declare only."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class HarnessStatusCommandInterface(Protocol):
    def run(self, *, as_json: bool, config: Path | None, environ: Mapping[str, str]) -> int:
        """Who holds the machine's lock, what is running and what was answered."""
        ...


@runtime_checkable
class HarnessDeadLettersCommandInterface(Protocol):
    def run(
        self,
        *,
        as_json: bool,
        include_answered: bool,
        config: Path | None,
        environ: Mapping[str, str],
    ) -> int:
        """The dead letters, unanswered unless asked for all. 0, or 2 on a bad configuration."""
        ...


@runtime_checkable
class HarnessRequeueCommandInterface(Protocol):
    def run(
        self,
        *,
        run_id: str,
        wait_seconds: int | None,
        full_output: bool,
        config: Path | None,
        environ: Mapping[str, str],
    ) -> int:
        """Answer one dead letter with a granted run, and exit with that run's code."""
        ...
