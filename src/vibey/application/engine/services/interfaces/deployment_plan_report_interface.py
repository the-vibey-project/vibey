# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `DeploymentPlanReport` offers: its fields and verdicts; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass
    from vibey.domain.engine.models.plan_evaluation import PlanEvaluation


@runtime_checkable
class DeploymentPlanReportInterface(Protocol):
    @property
    def spec_id(self) -> str: ...

    @property
    def scope_digest(self) -> str: ...

    @property
    def provider(self) -> str: ...

    @property
    def existing_resources(self) -> int: ...

    @property
    def previewed(self) -> bool: ...

    @property
    def evaluation(self) -> PlanEvaluation | None: ...

    @property
    def reason(self) -> str: ...

    @property
    def safe_for_apply(self) -> bool: ...

    def blocking_class(self) -> DeploymentFailureClass | None: ...

    def summary(self) -> str: ...

    def to_payload(self) -> dict[str, object]: ...
