# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Data transfer objects crossing the application/infrastructure boundary.
Unlike domain/ types these may be mutated by callers and are not required to
be pure -- they are shapes, not behavior."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.phase import Phase


@dataclass(frozen=True, slots=True)
class EnqueueRequest:
    project_id: UUID
    cycle: int
    phase: Phase
    kind: str
    idempotency_key: str
    payload: Mapping[str, object] = field(default_factory=dict)
    requirement: Mapping[str, object] = field(default_factory=dict)
    # No `priority`: a bump, through the grant, is the only way to reorder the queue
    # (ADR-0054). A priority on the request would be a second way with no grant.
    work_item_id: str | None = None
    max_attempts: int = 7
    run_after: datetime | None = None
    depends_on: tuple[UUID, ...] = ()
    depends_on_keys: tuple[str, ...] = ()
    """Dependencies named by idempotency key (same project) rather than job id:
    the only way to name a job whose id does not exist yet, i.e. an earlier
    request of the same `JobRepository.enqueue_batch`. Resolved inside the
    enqueue's own transaction; a key that names no job raises LookupError."""
