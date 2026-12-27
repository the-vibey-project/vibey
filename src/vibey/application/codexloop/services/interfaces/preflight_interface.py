# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Preflight` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.codexloop.contracts.probe_result import ProbeResult
    from vibey.application.codexloop.models.runner_context import RunnerContext


@runtime_checkable
class PreflightInterface(Protocol):
    @staticmethod
    async def preflight(ctx: RunnerContext) -> ProbeResult: ...
