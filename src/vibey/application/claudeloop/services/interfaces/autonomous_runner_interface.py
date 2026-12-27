# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.run_result import RunResult


@runtime_checkable
class AutonomousRunnerInterface(Protocol):
    async def run(self, *, initial_prompt: str, continue_prompt: str) -> RunResult: ...
