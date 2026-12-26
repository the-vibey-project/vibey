# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeploymentPlanEvaluator` offers; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.application.engine.services.interfaces.deployment_plan_report_interface import (
        DeploymentPlanReportInterface,
    )


@runtime_checkable
class DeploymentPlanEvaluatorInterface(Protocol):
    async def evaluate(self, spec: Any, client: Any) -> DeploymentPlanReportInterface: ...
