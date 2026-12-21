# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Use case: resume an existing thread by explicit id."""

from __future__ import annotations

from vibey.application.codexloop.dto import RunResult
from vibey.application.codexloop.runner import AutonomousRunner, RunnerContext
from vibey.domain.codexloop.session import Explicit


async def resume_thread(ctx: RunnerContext, thread_id: str, plan: str = "") -> RunResult:
    return await AutonomousRunner(ctx).run(Explicit(thread_id), plan)
