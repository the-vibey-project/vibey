# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity


@dataclass(frozen=True, slots=True)
class ProbeResult:
    outcome: CodexloopCapacity.CapacityState
    snapshot: PlanWindows | None = None
