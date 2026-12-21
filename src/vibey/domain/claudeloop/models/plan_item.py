# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.invalid_plan_error import InvalidPlanError


@dataclass(frozen=True, slots=True)
class PlanItem:
    """One unit of work parsed from a plan file's checkbox list."""

    text: str
    done: bool = False

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise InvalidPlanError("Plan item text must not be blank")
