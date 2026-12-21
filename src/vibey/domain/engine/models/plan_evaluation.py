# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence
from dataclasses import dataclass

from vibey.domain.engine.models.normalized_resource_change import NormalizedResourceChange


@dataclass(slots=True, frozen=True)
class PlanEvaluation:
    changes: Sequence[NormalizedResourceChange]
    total_estimated_monthly_cost_usd: float
    has_destructive_deletions: bool
    exceeds_budget: bool
    is_safe_for_automated_apply: bool
    blocking_reasons: Sequence[str]
