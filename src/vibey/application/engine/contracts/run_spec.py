# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from vibey.application.engine.contracts.run_web_access import RunWebAccess
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.isolation_level import IsolationLevel


@dataclass(frozen=True, slots=True)
class RunSpec:
    """What to run: the prompt/task plus the effort and isolation the
    adapter must translate into the engine's own flags."""

    run_id: UUID
    worktree_path: Path
    prompt: str
    effort: Effort
    isolation: IsolationLevel
    session_id: str | None = None  # set to resume a warm session
    # The run's capability document (SP-LOOPS Phase 4, R1), for an engine whose descriptor
    # takes one (`capabilities_flag`). A new session carries it; a resumed one never does.
    capabilities_file: Path | None = None
    # The run's web access (SP-LOOPS Phase 6, Task 5): its own grant from the running hub, or
    # none and why. None when the caller does not say: the session then has no web, and its
    # plan says nothing about it.
    web: "RunWebAccess | None" = None
    # The run's supersede key, its job id (ADR-0046 §6): a later attempt of the same key stops
    # a lower one, across both loops. None for a run no job owns.
    supersede_key: str | None = None
    # The job's attempt number; with `supersede_key`, the fence's high-water mark.
    attempt: int = 0
