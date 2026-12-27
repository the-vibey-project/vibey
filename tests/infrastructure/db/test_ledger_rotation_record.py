# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Rotation over real PostgreSQL (vibey#114): a window is queued, sealed and recorded, a
replay adds nothing, and every raw row stays."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from tests.fakes.system import FakeClock
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.models.success import Success
from vibey.application.engine.services.ledger_rotate_handler import LedgerRotateHandler
from vibey.application.engine.services.ledger_rotation_sweep import LedgerRotationSweep
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_rotation_record import (
    PostgresLedgerRotationRecord,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.services.ledger_window_sealer import LedgerWindowSealer


class SilentLog:
    def info(self, event: str, **fields: object) -> None: ...

    def warning(self, event: str, **fields: object) -> None:
        raise AssertionError(f"{event}: {fields}")

    def error(self, event: str, **fields: object) -> None: ...


async def test_a_window_is_queued_sealed_and_recorded_once(
    migrated_pool: MigratedDatabase, tmp_path: Path
) -> None:
    projects = PostgresProjectRepository(migrated_pool)
    project = await projects.create(
        "rotate",
        tmp_path,
        max_cycles=3,
        config={"ledger": {"standard_n": 5, "segment_records": 64}},
    )
    pid = project.project_id
    ledger = PostgresLedgerRepository(migrated_pool)
    for n in range(70):
        payload: dict[str, object] = {"n": n}
        await ledger.append(
            LedgerEventDraft(
                project_id=pid,
                cycle=1,
                phase=Phase.BUILD,
                kind=EventKind.TURN_COMPLETED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=uuid4(),
                provenance=Provenance.AGENT,
                produced_at=datetime.now(UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
    before = await ledger.range(pid, from_seq=1, to_seq=70)
    record = PostgresLedgerRotationRecord(migrated_pool, ledger)
    jobs = PostgresJobRepository(migrated_pool)
    sweep = LedgerRotationSweep(
        projects=projects,
        record=record,
        jobs=jobs,
        clock=FakeClock(),
        logger=SilentLog(),
        interval_seconds=60,
    )
    assert await record.sealed_through(pid) == 0

    (window,) = await sweep.run(pid)
    assert await sweep.run(pid) == ()
    job = await jobs.claim(pid, owner="w", lease=timedelta(minutes=5))
    assert job is not None and job.kind == "ledger.rotate" and job.cycle == 0

    handler = LedgerRotateHandler(
        sealer=LedgerWindowSealer(ledger, PostgresLedgerSegmentStore(migrated_pool)),
        record=record,
        clock=FakeClock(),
    )
    assert isinstance(await handler.handle(job), Success)
    assert isinstance(await handler.handle(job), Success)

    assert window.subject == "1-64"
    assert await record.sealed_through(pid) == 64
    sealed = [
        e for e in await ledger.all_for_project(pid) if e.kind is EventKind.LEDGER_SEGMENT_SEALED
    ]
    assert len(sealed) == 1 and sealed[0].payload["records"] == 64
    assert await ledger.range(pid, from_seq=1, to_seq=70) == before
    with pytest.raises(ValueError, match="does not know"):
        await record.record_sealed(replace(job, phase=UnrecognizedPhase("later")), {})
