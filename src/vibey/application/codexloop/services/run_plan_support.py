# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.codexloop.contracts.run_result import RunResult
from vibey.application.codexloop.models.runner_context import RunnerContext
from vibey.application.codexloop.services.autonomous_runner import AutonomousRunner
from vibey.application.codexloop.services.interfaces.run_plan_support_interface import (
    RunPlanSupportInterface,
)
from vibey.domain.codexloop.models.session_support import SessionSupport


class RunPlanSupport(RunPlanSupportInterface):
    """Use case: drive a new run from a markdown work plan."""

    @staticmethod
    async def run_plan(
        ctx: RunnerContext, selector: SessionSupport.SessionSelector, plan: str
    ) -> RunResult:
        return await AutonomousRunner(ctx).run(selector, plan)
