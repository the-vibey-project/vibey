# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class FenceHolder:
    """Who holds a worktree: the run, its supersede key and attempt, and its deadline.
    `engine_id` names the runner, so a superseding stop is written in the shape it reads."""

    run_id: UUID
    key: str | None
    attempt: int
    loop_id: str
    engine_id: str
    instance: str
    run_dir: str | None
    started_at: datetime
    deadline_at: datetime

    def __post_init__(self) -> None:
        if self.attempt < 0:
            raise ValueError("FenceHolder.attempt must be at least 0")
        if self.started_at.utcoffset() is None or self.deadline_at.utcoffset() is None:
            raise ValueError("FenceHolder times must be timezone-aware")
