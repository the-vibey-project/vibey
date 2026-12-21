# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.services.job import StoredJobState
from vibey.domain.engine.services.phase_support import StoredPhase


@dataclass(frozen=True, slots=True)
class JobRecord:
    """A job row. `phase` and `state` are read forward-compatibly (vibey#287);
    the claim never hands a worker a job whose phase it does not know."""

    id: UUID
    project_id: UUID
    cycle: int
    phase: StoredPhase
    kind: str
    state: StoredJobState
    priority: int
    work_item_id: str | None
    payload: Mapping[str, object]
    requirement: Mapping[str, object]
    idempotency_key: str
    attempts: int
    max_attempts: int
    run_after: datetime
    lease_owner: str | None
    lease_expires_at: datetime | None
    assigned_engine: str | None
    last_error: Mapping[str, object] | None
    created_at: datetime
    updated_at: datetime
    bump_seq: int | None = None
    """The job's place among bumped jobs (ADR-0054), or None in normal order. Last,
    with a default, so a record built before the column existed still builds."""
    bump_named: bool = False
    """True when bumped (or enqueued prioritised) by name and not since un-bumped; false
    for a job pulled into the lane as a named job's dependency (ADR-0054)."""
