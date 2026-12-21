# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

from vibey.application.claudeloop.contracts.run_result import RunResult
from vibey.application.claudeloop.services.autonomous_runner import AutonomousRunner
from vibey.application.claudeloop.services.interfaces.run_plan_interface import RunPlanInterface
from vibey.domain.claudeloop.services.completion_support import CompletionSupport
from vibey.domain.claudeloop.services.work_plan import WorkPlan


class RunPlan(RunPlanInterface):
    """Use case: seed a fresh session from a plan file and run it to completion."""

    _DONE_INSTRUCTION_TEMPLATE = (
        "{prompt}\n\n"
        "---\n"
        "Process note (from the automation running you, not the user): this session "
        "may be resumed automatically across multiple turns if you get cut off. "
        "If, and only if, the ENTIRE task above is now fully complete with nothing "
        "left to do, end your final message with this exact line on its own: "
        "{marker}\n"
        "If any work remains -- including work you were mid-way through -- do NOT "
        "include that line, so the automation knows to resume you."
    )

    @staticmethod
    def with_done_marker_instruction(
        prompt_text: str, done_marker: str = CompletionSupport.DEFAULT_DONE_MARKER
    ) -> str:
        """Ported from legacy/claude_autoresume.py's with_done_marker_instruction()
        (lines 232-248) as the fallback path for models without structured output."""
        return RunPlan._DONE_INSTRUCTION_TEMPLATE.format(prompt=prompt_text, marker=done_marker)

    @staticmethod
    async def run_from_plan_file(
        runner: AutonomousRunner,
        plan_path: Path,
        *,
        continue_prompt: str = "Continue exactly where you left off.",
        done_marker: str | None = None,
    ) -> RunResult:
        raw_text = plan_path.read_text(encoding="utf-8")
        plan = WorkPlan.parse(raw_text)
        marker = done_marker or CompletionSupport.DEFAULT_DONE_MARKER
        initial_prompt = RunPlan.with_done_marker_instruction(plan.raw_text, done_marker=marker)
        continue_with_marker = RunPlan.with_done_marker_instruction(
            continue_prompt, done_marker=marker
        )
        return await runner.run(initial_prompt=initial_prompt, continue_prompt=continue_with_marker)

    @staticmethod
    def parse_plan_file(plan_path: Path) -> WorkPlan:
        return WorkPlan.parse(plan_path.read_text(encoding="utf-8"))
