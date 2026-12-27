# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.infrastructure.gh.services.interfaces.loop_ask_runner_interface import (
    LoopAskRunnerInterface,
)


@runtime_checkable
class SubprocessLoopAskRunnerInterface(LoopAskRunnerInterface, Protocol):
    """The loop command as a child process."""
