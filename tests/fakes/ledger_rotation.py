# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One project's ledger, queue and segment store, for the `ledger.rotate` sweep and job."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from tests.application.fakes import FakeJobRepository
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.job_record import JobRecord
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.services.ledger_rotate_handler import LedgerRotateHandler
from vibey.application.engine.services.ledger_rotation_sweep import LedgerRotationSweep
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.services.ledger_window_sealer import LedgerWindowSealer

NOW = datetime(2026, 1, 1, tzinfo=UTC)


class RotationProjects:
    def __init__(self, record: ProjectRecord) -> None:
        self.record = record

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        return self.record if project_id == self.record.project_id else None

    async def get_latest(self) -> ProjectRecord | None:
        return self.record

    async def list_all(self) -> tuple[ProjectRecord, ...]:
        return (self.record,)


class RotationLog:
    def __init__(self) -> None:
        self.events: list[str] = []

    def info(self, event: str, **fields: object) -> None:
        self.events.append(event)

    def warning(self, event: str, **fields: object) -> None:
        self.events.append(event)

    def error(self, event: str, **fields: object) -> None:
        self.events.append(event)


class OneSegmentSealer:
    """Hands back the segment it was built with."""

    def __init__(self, segment: LedgerSegment) -> None:
        self._segment = segment

    async def seal(self, project_id: UUID, *, first_seq: int, last_seq: int) -> LedgerSegment:
        return self._segment


class RotationRecord:
    """`sealed` stands for segments another run stored."""

    def __init__(self, ledger: InMemoryLedgerRepository, segments: FaultableLedgerSegmentStore):
        self._ledger = ledger
        self._segments = segments
        self.sealed = 0
        self.events: list[tuple[EventKind, Mapping[str, object]]] = []

    async def latest_seq(self, project_id: UUID) -> int:
        return len(await self._ledger.all_for_project(project_id))

    async def sealed_through(self, project_id: UUID) -> int:
        held = await self._segments.segments_for_project(project_id)
        return max([self.sealed, *(segment.last_seq for segment in held)])

    async def sealed_recorded(self, project_id: UUID, segment_digest: str) -> bool:
        return any(p["segment_digest"] == segment_digest for _, p in self.events)

    async def record_sealed(self, job: JobRecord, payload: Mapping[str, object]) -> None:
        self.events.append((EventKind.LEDGER_SEGMENT_SEALED, dict(payload)))


class RotationWorld:
    def __init__(self, config: Mapping[str, object], *, rows: int) -> None:
        self.project_id = uuid4()
        self.clock = FakeClock()
        self.log = RotationLog()
        self.jobs = FakeJobRepository()
        self.ledger = InMemoryLedgerRepository(
            None, stored=[self._event(seq) for seq in range(1, rows + 1)]
        )
        self.segments = FaultableLedgerSegmentStore()
        self.record = RotationRecord(self.ledger, self.segments)
        self.projects = RotationProjects(
            ProjectRecord(
                project_id=self.project_id,
                name="p",
                repo_path=Path("repo"),
                phase=Phase.BUILD,
                cycle=1,
                max_cycles=10,
                config=config,
                created_at=NOW,
                updated_at=NOW,
            )
        )

    def _event(self, seq: int) -> LedgerEvent:
        payload: dict[str, object] = {"text": f"record {seq}"}
        return LedgerEvent(
            event_id=uuid4(),
            project_id=self.project_id,
            cycle=1,
            phase=Phase.BUILD,
            seq=seq,
            kind=EventKind.TURN_COMPLETED,
            engine_id=None,
            job_id=None,
            causation_id=None,
            correlation_id=uuid4(),
            provenance=Provenance.TRUSTED,
            produced_at=NOW,
            payload=payload,
            digest=Ledger.digest_event(payload),
        )

    def sweep(self) -> LedgerRotationSweep:
        return LedgerRotationSweep(
            projects=self.projects,
            record=self.record,
            jobs=self.jobs,
            clock=self.clock,
            logger=self.log,
            interval_seconds=60,
        )

    def sealer(self) -> LedgerWindowSealer:
        return LedgerWindowSealer(self.ledger, self.segments)

    def handler(self) -> LedgerRotateHandler:
        return LedgerRotateHandler(
            sealer=self.sealer(),
            record=self.record,
            clock=self.clock,
        )

    def rotate_job(self, first_seq: int, last_seq: int, *, codec: str = "jsonl+zlib") -> JobRecord:
        job = JobRecord(
            id=uuid4(),
            project_id=self.project_id,
            cycle=0,
            phase=Phase.BUILD,
            kind="ledger.rotate",
            state=JobState.LEASED,
            priority=0,
            work_item_id=None,
            payload={"first_seq": first_seq, "last_seq": last_seq, "codec": codec},
            requirement={},
            idempotency_key=f"{first_seq}-{last_seq}",
            attempts=1,
            max_attempts=7,
            run_after=NOW,
            lease_owner=None,
            lease_expires_at=None,
            assigned_engine=None,
            last_error=None,
            created_at=NOW,
            updated_at=NOW,
        )
        return job

    def ready(self, job: JobRecord) -> JobRecord:
        """The job as it sits in the queue before a worker claims it."""
        return replace(job, state=JobState.READY, attempts=0)
