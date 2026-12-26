# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One project the explorer does not come back to, and why."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SkipRecord:
    repository: str
    reason: str
    recorded_at: datetime
    source_url: str

    def __post_init__(self) -> None:
        if not self.repository:
            raise ValueError("a skip needs the candidate's repository")
        if self.recorded_at.utcoffset() is None:
            raise ValueError("a skip's recorded_at must be timezone-aware")
