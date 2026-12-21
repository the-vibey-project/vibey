# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `IacValidator` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.cost_boundary import CostBoundary
    from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange
    from vibey.domain.engine.models.plan_evaluation import PlanEvaluation


@runtime_checkable
class IacValidatorInterface(Protocol):
    def validate_syntax(self, provider: str, content: str) -> bool: ...

    def normalize_arm_what_if(
        self, what_if_json: Mapping[str, Any]
    ) -> Sequence[NormalizedResourceChange]: ...

    def evaluate_plan(
        self, changes: Sequence[NormalizedResourceChange], cost_boundary: CostBoundary
    ) -> PlanEvaluation: ...
