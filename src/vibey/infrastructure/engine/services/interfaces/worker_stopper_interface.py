# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.engine.models.stop_plan import StopPlan
    from vibey.infrastructure.engine.models.stop_report import StopReport


@runtime_checkable
class WorkerStopperInterface(Protocol):
    """Finds this user's `vibey worker` processes and stops them and what they started."""

    def plan(self, project_id: str | None = ..., *, include_shared: bool = ...) -> StopPlan:
        """This user's workers; with `project_id`, only that project's, and the shared ones
        (`--all-projects`, or none named) in `left_running` unless `include_shared`."""
        ...

    def stop(self, plan: StopPlan, *, grace_seconds: float) -> StopReport:
        """SIGTERM everything in the plan, wait up to `grace_seconds`, SIGKILL what is left."""
        ...
