# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GateResult:
    """A verification gate's raw subprocess outcome.

    Distinct from `domain.handoff.GateResult`, which is the no-loss gate's
    verdict -- same word, unrelated concepts.
    """

    returncode: int
    stdout: str
    stderr: str
    # False when the command never started (program not found, not permitted, not an
    # executable). Never inferred from the exit code: a command that ran can exit 127 too.
    started: bool = True
    # The program that could not be started; empty when it started.
    program: str = ""
    # Where the whole output of a failed command was kept; empty when it was not.
    log_path: str = ""
