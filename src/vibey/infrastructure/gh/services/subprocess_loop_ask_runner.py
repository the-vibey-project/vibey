# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

import subprocess  # nosec B404
from collections.abc import Sequence

from vibey.infrastructure.gh.services.interfaces.subprocess_loop_ask_runner_interface import (
    SubprocessLoopAskRunnerInterface,
)


class SubprocessLoopAskRunner(SubprocessLoopAskRunnerInterface):
    """Its own runner, not fit's and tidy's (10.e): a review is bounded end to end, and that
    runner runs its commands with no deadline."""

    def run(self, argv: Sequence[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(  # nosec B603 - argv is a list, never a shell string
                list(argv), capture_output=True, text=True, timeout=timeout, check=False
            )
        except subprocess.TimeoutExpired as error:
            # `review()` and `triage()` catch `TimeoutError`, not `TimeoutExpired`.
            raise TimeoutError(f"{argv[0]} did not answer within {timeout}s") from error
