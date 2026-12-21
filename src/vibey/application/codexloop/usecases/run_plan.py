# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Use case: drive a new run from a markdown work plan."""

from __future__ import annotations

from vibey.application.codexloop.dto import RunResult
from vibey.application.codexloop.runner import AutonomousRunner, RunnerContext
from vibey.domain.codexloop.session import SessionSelector


async def run_plan(ctx: RunnerContext, selector: SessionSelector, plan: str) -> RunResult:
    return await AutonomousRunner(ctx).run(selector, plan)
