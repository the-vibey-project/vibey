# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.models.change_action import ChangeAction


@dataclass(slots=True, frozen=True)
class NormalizedResourceChange:
    resource_id: str
    resource_type: str
    action: ChangeAction
    estimated_monthly_cost_usd: float = 0.0
    details: Mapping[str, object] = field(default_factory=dict)
