# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PlanWriter` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.contracts.run_spec import RunSpec


@runtime_checkable
class PlanWriterInterface(Protocol):
    @staticmethod
    def plan_path(spec: RunSpec) -> Path: ...

    @staticmethod
    def write_plan(spec: RunSpec) -> Path:
        """Atomically replace the plan consumed by the concrete runner argv."""
        ...
