# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RankedIssue:
    number: int
    title: str
    priority: str
    bumped: bool
    created_at: str

    @property
    def rank(self) -> tuple[int, int, str]:
        from vibey.infrastructure.gh.services.issue_triage import IssueTriage

        return (
            0 if self.bumped else 1,
            IssueTriage.PRIORITIES.index(self.priority),
            self.created_at,
        )
