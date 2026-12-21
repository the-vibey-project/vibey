# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Use case: probe capacity without spending a real turn."""

from __future__ import annotations

from vibey.application.codexloop.dto import ProbeResult
from vibey.application.codexloop.runner import RunnerContext


async def preflight(ctx: RunnerContext) -> ProbeResult:
    return await ctx.probe.probe()
