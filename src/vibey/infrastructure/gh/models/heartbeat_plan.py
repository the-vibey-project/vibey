# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.runner_file import RunnerFile


@dataclass(frozen=True)
class HeartbeatPlan:
    """Everything one heartbeat install writes, and what it runs."""

    label: str
    scheduler: str
    repository: str
    remote_url: str
    python: str
    clone: Path
    log: Path
    record: Path
    interval_minutes: int
    files: tuple[RunnerFile, ...]
