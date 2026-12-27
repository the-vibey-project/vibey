# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.commit_record import CommitRecord


@dataclass(frozen=True)
class CommitRange:
    """`base...head` as the forge compared it. `total` counts every commit in the range,
    `commits` only those read, so `total - len(commits)` is what was never read."""

    status: str
    total: int
    commits: tuple[CommitRecord, ...]
    html_url: str
