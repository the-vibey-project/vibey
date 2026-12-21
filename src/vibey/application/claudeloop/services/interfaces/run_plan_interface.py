# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunPlan` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.claudeloop.contracts.run_result import RunResult
    from vibey.application.claudeloop.services.interfaces.autonomous_runner_interface import (
        AutonomousRunnerInterface,
    )
    from vibey.domain.claudeloop.services.interfaces.work_plan_interface import WorkPlanInterface


@runtime_checkable
class RunPlanInterface(Protocol):
    @staticmethod
    def with_done_marker_instruction(prompt_text: str, done_marker: str = ...) -> str:
        """Ported from legacy/claude_autoresume.py's with_done_marker_instruction() (lines 232-248) as the fallback path for models without structured output."""
        ...

    @staticmethod
    async def run_from_plan_file(
        runner: AutonomousRunnerInterface,
        plan_path: Path,
        *,
        continue_prompt: str = ...,
        done_marker: str | None = ...,
    ) -> RunResult: ...

    @staticmethod
    def parse_plan_file(plan_path: Path) -> WorkPlanInterface: ...
