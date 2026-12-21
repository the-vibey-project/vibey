# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `RunPlanSupport` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.contracts.run_result import RunResult
    from vibey.application.codexloop.models.runner_context import RunnerContext


@runtime_checkable
class RunPlanSupportInterface(Protocol):
    @staticmethod
    async def run_plan(ctx: RunnerContext, selector: Any, plan: str) -> RunResult: ...
