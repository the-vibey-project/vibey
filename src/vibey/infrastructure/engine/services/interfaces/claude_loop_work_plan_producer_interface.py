# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.work_plan_producer_interface import (
    WorkPlanProducerInterface,
)


@runtime_checkable
class ClaudeLoopWorkPlanProducerInterface(WorkPlanProducerInterface, Protocol):
    """The paid Claude-loop decomposition provider."""
