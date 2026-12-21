# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class WindowExhausted:
    resets_at: datetime | None = None
    rate_limit_type: str | None = None
