# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.codexloop.contracts.run_result import RunResult
from vibey.application.codexloop.models.runner_context import RunnerContext
from vibey.application.codexloop.services.autonomous_runner import AutonomousRunner
from vibey.application.codexloop.services.interfaces.resume_thread_interface import (
    ResumeThreadInterface,
)
from vibey.domain.codexloop.models.explicit import Explicit


class ResumeThread(ResumeThreadInterface):
    """Use case: resume an existing thread by explicit id."""

    @staticmethod
    async def resume_thread(ctx: RunnerContext, thread_id: str, plan: str = "") -> RunResult:
        return await AutonomousRunner(ctx).run(Explicit(thread_id), plan)
