# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.claudeloop.models.invalid_session_selector_error import (
    InvalidSessionSelectorError,
)


@dataclass(frozen=True, slots=True)
class PlanFileSelector:
    """Start a brand-new session seeded from the contents of a plan file."""

    plan_path: str

    def __post_init__(self) -> None:
        if not self.plan_path.strip():
            raise InvalidSessionSelectorError("plan_path must not be blank")
