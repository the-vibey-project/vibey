# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from vibey.application.engine.contracts.enqueue_request import EnqueueRequest
    from vibey.application.engine.contracts.job_record import JobRecord
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.phase import Phase


@runtime_checkable
class JobRepositoryInterface(Protocol):
    async def enqueue(self, request: EnqueueRequest) -> JobRecord:
        """Idempotent: a second enqueue with the same (project_id,
        idempotency_key) returns the existing row rather than creating a
        duplicate."""
        ...

    async def enqueue_batch(self, requests: Sequence[EnqueueRequest]) -> tuple[JobRecord, ...]:
        """All-or-nothing `enqueue`: every request commits in ONE transaction,
        or none does, so a crash part-way through leaves nothing behind.

        Each request is idempotent exactly as `enqueue` is, so replaying a
        batch returns the rows it already made rather than duplicating them.
        Requests are processed in order; a request's `depends_on_keys` may
        name an earlier request of the batch or a job already enqueued, and a
        key that names neither raises LookupError and rolls the batch back.
        Returns one record per request, in request order."""
        ...

    async def list_for_cycle(
        self, project_id: UUID, *, cycle: int, kind: str
    ) -> tuple[JobRecord, ...]:
        """Every job of `kind` in this project's `cycle`, whatever its state,
        oldest first."""
        ...

    async def claim(self, project_id: UUID, *, owner: str, lease: timedelta) -> JobRecord | None:
        """Claims the highest-priority ready job whose dependencies have all
        succeeded, or None if there is nothing claimable right now.

        Only a job in a phase this vibey knows, of a project in a phase this vibey
        knows, is claimable (vibey#287): a phase a newer vibey added is left for a
        worker that knows what it means, never guessed at."""
        ...

    async def claimable_projects(self) -> tuple[UUID, ...]:
        """Every project with a job `claim` would hand out now, ordered by that project's
        next job in the claim's own order (bump, priority, due time).

        A worker serving every project (#1189) asks this, then claims through `claim`
        project by project: the claim stays the one place a job is leased, so every
        per-project rule it enforces still holds. Read-only; a project listed here may
        have been drained by another worker by the time its claim runs, and that claim
        simply returns None."""
        ...

    async def heartbeat(self, job_id: UUID, *, owner: str, lease: timedelta) -> bool: ...

    async def ack(self, job_id: UUID, *, owner: str) -> bool: ...

    async def nack(self, job_id: UUID, *, owner: str, error: Mapping[str, object]) -> bool: ...

    async def defer(
        self,
        job_id: UUID,
        *,
        owner: str,
        retry_at: datetime,
        error: Mapping[str, object],
        keep_last_error: bool = False,
    ) -> bool:
        """Releases a capacity-blocked lease without consuming a failure attempt."""
        ...

    async def remove_dependencies(
        self, job_id: UUID, depends_on: Sequence[UUID], payload: Mapping[str, object]
    ) -> bool:
        """Stop a job that has not started waiting for those jobs, replacing its payload
        in the same transaction. False, changing nothing, once it has started."""
        ...

    async def replace_payload(self, job_id: UUID, payload: Mapping[str, object]) -> bool:
        """Give a job that is waiting to run another payload. False, changing nothing,
        when it is running or settled."""
        ...

    async def park(
        self, job_id: UUID, *, owner: str, error: Mapping[str, object] | None = None
    ) -> bool:
        """Marks the job awaiting_human and releases its lease immediately,
        without counting as a failure attempt. `error` becomes the job's `last_error`;
        without one the column is left as it was."""
        ...

    async def grant_attempts(self, job_id: UUID, *, owner: str, max_attempts: int) -> bool:
        """Durably widens this job's attempt bound to a human's grant.

        ADR-0024: a bounded ladder ends in a park that can grant more. The
        grant has to reach the row, because `nack` decides 'failed' from the
        row's own `max_attempts` -- a grant that lived only in the answered
        gate would be spent by the very next nack. Lease-guarded like every
        other write, and it never narrows: a value at or below the current
        bound is a no-op returning False.
        """
        ...

    async def reap(self) -> int:
        """Reclaims jobs whose lease has expired. Returns the count
        reclaimed."""
        ...

    async def recover_leased(self, project_id: UUID | None) -> int:
        """Returns every `leased` job -- of one project, or of every project when
        `project_id` is None -- to `ready`, clearing its lease and its assigned engine,
        whether or not the lease has expired. The operator's `vibey recover`, for jobs a
        crashed worker left behind. Returns how many it put back."""
        ...

    async def count_leased(self, project_id: UUID | None) -> int:
        """How many jobs `recover_leased` would put back: its dry run."""
        ...

    async def assign_engine(self, job_id: UUID, *, owner: str, engine_id: EngineId) -> bool:
        """Durably records which engine this attempt selected. Guarded by the
        lease so a zombie worker whose lease expired (and whose job was
        reclaimed by someone else) can never overwrite the new owner's
        selection. On a retry, the previous attempt's value is the
        "previous engine" input to forced-rotation exclusion."""
        ...

    async def count_unsettled(
        self, project_id: UUID, *, cycle: int, phase: Phase, exclude: UUID | None = ...
    ) -> int:
        """Counts this cycle+phase's jobs not yet in a terminal state
        (succeeded/failed/cancelled). `exclude` lets the caller ask "am I the
        last one?" from inside its own still-leased job."""
        ...

    async def queue_depth(self, project_id: UUID) -> Mapping[Any, int]:
        """Returns the number of jobs by state for the given project. Every
        `JobState` member is present; a state a newer vibey added is counted under
        its stored name (vibey#287)."""
        ...

    async def get(self, job_id: UUID) -> JobRecord | None: ...
