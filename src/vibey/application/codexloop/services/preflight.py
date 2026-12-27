# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.codexloop.contracts.probe_result import ProbeResult
from vibey.application.codexloop.models.runner_context import RunnerContext
from vibey.application.codexloop.services.interfaces.preflight_interface import PreflightInterface


class Preflight(PreflightInterface):
    """Use case: probe capacity without spending a real turn."""

    @staticmethod
    async def preflight(ctx: RunnerContext) -> ProbeResult:
        return await ctx.probe.probe()
