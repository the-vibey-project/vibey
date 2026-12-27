# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.codexloop.models.rate_limit_window import RateLimitWindow


@dataclass(frozen=True, slots=True)
class PlanWindows:
    primary: RateLimitWindow | None
    secondary: RateLimitWindow | None
    plan_type: str | None
    limit_reached: str | None
