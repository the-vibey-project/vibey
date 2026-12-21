# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class WindowExhausted:
    """A rate-limit window (five_hour / seven_day / seven_day_opus / seven_day_sonnet /
    overage) has been rejected. `resets_at` is the trusted reset instant when known;
    when None, the caller must fall back to a configured wait interval rather than
    assuming any particular reset time."""

    rate_limit_type: str
    resets_at: datetime | None = None
