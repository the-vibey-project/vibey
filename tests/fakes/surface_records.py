# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory surface-operation and dead-letter stores.

They keep what PostgreSQL would hand back: JSON columns come back as JSON reads
them, and a failed call changes nothing.
"""

import json
from dataclasses import fields, replace
from datetime import datetime
from uuid import UUID, uuid4

from tests.fakes.system import FakeClock
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.models.surface_dead_letter_record import SurfaceDeadLetterRecord
from vibey.infrastructure.engine.models.surface_operation_record import SurfaceOperationRecord
from vibey.infrastructure.engine.models.surface_operation_state import SurfaceOperationState


class InMemorySurfaceOperationRepository:
    def __init__(self, clock: ClockInterface | None = None) -> None:
        self._clock = FakeClock() if clock is None else clock
        self._rows: dict[tuple[str, str], SurfaceOperationRecord] = {}
        self._failure: BaseException | None = None

    def fail_next(self, exc: BaseException) -> None:
        self._failure = exc

    def _fail_if_told(self) -> None:
        failure, self._failure = self._failure, None
        if failure is not None:
            raise failure

    async def get(self, surface: str, op_id: str) -> SurfaceOperationRecord | None:
        self._fail_if_told()
        return self._rows.get((surface, op_id))

    async def start(
        self,
        *,
        surface: str,
        op_id: str,
        operation: str,
        request_digest: str,
        request_id: str,
        instance: str,
    ) -> bool:
        self._fail_if_told()
        if (surface, op_id) in self._rows:
            return False
        now = self._clock.now()
        self._rows[(surface, op_id)] = SurfaceOperationRecord(
            surface=surface,
            op_id=op_id,
            operation=operation,
            request_digest=request_digest,
            state=SurfaceOperationState.STARTED,
            result=None,
            detail="",
            request_id=request_id,
            instance=instance,
            attempts=1,
            created_at=now,
            updated_at=now,
        )
        return True

    async def restart(self, *, surface: str, op_id: str, request_id: str, instance: str) -> bool:
        self._fail_if_told()
        row = self._rows.get((surface, op_id))
        over = (SurfaceOperationState.FAILED, SurfaceOperationState.PARKED)
        if row is None or row.state not in over:
            return False
        self._rows[(surface, op_id)] = replace(
            row,
            state=SurfaceOperationState.STARTED,
            attempts=row.attempts + 1,
            request_id=request_id,
            instance=instance,
            detail="",
            updated_at=self._clock.now(),
        )
        return True

    async def finish(
        self,
        *,
        surface: str,
        op_id: str,
        state: SurfaceOperationState,
        result: object = None,
        detail: str = "",
        expected: SurfaceOperationState | None = None,
    ) -> bool:
        self._fail_if_told()
        if state is SurfaceOperationState.STARTED:
            raise ValueError("an operation is started with start() or restart(), not finish()")
        row = self._rows.get((surface, op_id))
        if row is None or (expected is not None and row.state is not expected):
            return False
        done = state is SurfaceOperationState.DONE
        self._rows[(surface, op_id)] = replace(
            row,
            state=state,
            result=json.loads(json.dumps(result)) if done else None,
            detail=detail[:2000],
            updated_at=self._clock.now(),
        )
        return True


class InMemorySurfaceDeadLetterRepository:
    def __init__(self, clock: ClockInterface | None = None) -> None:
        self._clock = FakeClock() if clock is None else clock
        self._rows: dict[UUID, SurfaceDeadLetterRecord] = {}
        self._failure: BaseException | None = None

    def fail_next(self, exc: BaseException) -> None:
        self._failure = exc

    def _fail_if_told(self) -> None:
        failure, self._failure = self._failure, None
        if failure is not None:
            raise failure

    async def record(self, entry: SurfaceDeadLetterEntry) -> bool:
        self._fail_if_told()
        key = (entry.surface, entry.dedupe_key)
        if any((row.surface, row.dedupe_key) == key for row in self._rows.values()):
            return False
        values = {field.name: getattr(entry, field.name) for field in fields(entry)}
        values["detail"] = entry.detail[:2000]
        values["request"] = json.loads(json.dumps(dict(entry.request)))
        identity = uuid4()
        self._rows[identity] = SurfaceDeadLetterRecord(
            **values,
            id=identity,
            recorded_at=self._clock.now(),
            answered_at=None,
            answered_by=None,
            requeue_request_id=None,
        )
        return True

    async def get(self, dead_letter_id: UUID) -> SurfaceDeadLetterRecord | None:
        self._fail_if_told()
        return self._rows.get(dead_letter_id)

    async def recent(
        self, *, surface: str | None = None, include_answered: bool = False, limit: int = 100
    ) -> tuple[SurfaceDeadLetterRecord, ...]:
        self._fail_if_told()
        if not 1 <= limit <= 1000:
            raise ValueError(f"limit must be between 1 and 1000, not {limit}")
        found = [
            row
            for row in self._rows.values()
            if (surface is None or row.surface == surface)
            and (include_answered or row.answered_at is None)
        ]
        found.sort(key=lambda row: (row.dead_lettered_at, row.id), reverse=True)
        return tuple(found[:limit])

    async def mark_answered(
        self,
        dead_letter_id: UUID,
        *,
        answered_by: str,
        requeue_request_id: str | None,
        at: datetime,
    ) -> bool:
        self._fail_if_told()
        if not answered_by:
            raise ValueError("answered_by must name who answered")
        row = self._rows.get(dead_letter_id)
        if row is None or row.answered_at is not None:
            return False
        self._rows[dead_letter_id] = replace(
            row, answered_at=at, answered_by=answered_by, requeue_request_id=requeue_request_id
        )
        return True
