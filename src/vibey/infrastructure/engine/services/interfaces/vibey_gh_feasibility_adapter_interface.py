# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Protocol, runtime_checkable

from vibey.application.engine.services.interfaces.run_feasibility_evaluator_interface import (
    RunFeasibilityEvaluatorInterface,
)


@runtime_checkable
class VibeyGhFeasibilityAdapterInterface(RunFeasibilityEvaluatorInterface, Protocol):
    """Adapts vibey-gh's three-valued feasibility engine to the conductor."""
