# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.runner_file import RunnerFile


@dataclass(frozen=True)
class RunnerPlan:
    """Everything one install writes, resolved against one home directory."""

    label: str
    repository: str
    repo_url: str
    # The unit that keeps the supervisor alive: a LaunchAgent plist, or a `.service`.
    plist: Path
    files: tuple[RunnerFile, ...]
    scheduler: str = "launchd"
    # Where the unit appends the supervisor's output; its directory must exist first.
    log: Path | None = None
