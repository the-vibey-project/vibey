# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from uuid import UUID

from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.services.bus_dead_letter_handler import BusDeadLetterHandler
from vibey.application.engine.services.interfaces.bus_dead_letter_gate_interface import (
    BusDeadLetterGateInterface,
)
from vibey.application.engine.services.interfaces.delivery_exhausted_gate_interface import (
    DeliveryExhaustedGateInterface,
)
from vibey.application.engine.services.queue_reaper import QueueReaper
from vibey.domain.engine.models.held_work import HeldWork
from vibey.domain.engine.models.holder_state import HolderState
from vibey.domain.engine.models.lease_reap_incomplete import LeaseReapIncomplete
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.queue_depth import QueueDepth
from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_source import ReapSource
from vibey.domain.engine.models.reap_thresholds import (
    ReapThresholds,
)
from vibey.domain.engine.services.dead_letter import DeadLetter
from vibey.domain.engine.services.interfaces.queue_reap_policy_interface import (
    QueueReapPolicyInterface,
)
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.domain.engine.services.queue_reap import QueueReap
from vibey.domain.engine.services.reap_verdict import ReapVerdict
from vibey.infrastructure.engine.repositories.dispatch_outbox_writer import DispatchOutboxWriter
from vibey.infrastructure.engine.repositories.dispatch_statements import DispatchStatements
from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_queue_reap_store_interface import (
    PostgresQueueReapStoreInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.ledgered_dispatch_outbox_writer import (
    LedgeredDispatchOutboxWriter,
)
from vibey.infrastructure.engine.repositories.queue_reap_statements import QueueReapStatements
from vibey.infrastructure.engine.repositories.queue_reap_store_support import QueueReapStoreSupport
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.reap_event_draft_builder_interface import (
    ReapEventDraftBuilderInterface,
)


class PostgresQueueReapStore(PostgresQueueReapStoreInterface):
    """Reaps the job queue's leases, measures its ready work and parks dead letters,
    each write in one transaction with its ledger event."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        thresholds: ReapThresholds = QueueReapStoreSupport.DEFAULT_THRESHOLDS,
        policy: QueueReapPolicyInterface = QueueReap.queue_reap_policy(),
        drafts: ReapEventDraftBuilderInterface | None = None,
        job_drafts: JobEventDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        exhausted_gate: DeliveryExhaustedGateInterface = QueueReaper.delivery_exhausted_gate(),
        dead_letter_gate: BusDeadLetterGateInterface = BusDeadLetterHandler.bus_dead_letter_gate(),
        writer: DispatchOutboxWriterInterface | None = None,
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        if drafts is None:
            drafts = QueueReapStoreSupport.reap_event_drafts()
        self._orm = orm
        self._statements = QueueReapStatements()
        self._dispatches = DispatchStatements()
        self._writer = (
            LedgeredDispatchOutboxWriter(DispatchOutboxWriter()) if writer is None else writer
        )
        self._thresholds = thresholds
        self._policy = policy
        self._drafts = drafts
        self._job_drafts = job_drafts if job_drafts is not None else JobEventDraftBuilder()
        self._appender = appender
        self._exhausted_gate = exhausted_gate
        self._dead_letter_gate = dead_letter_gate
        self._tiered = tiered or TieredEventTable()

    async def preview_leases(self) -> tuple[ReapVerdict, ...]:
        statement = self._statements.expired(QueueReapStoreSupport.KNOWN_PHASES)
        async with self._orm.connect() as conn:
            now = await conn.scalar(self._statements.now())
            rows = (await conn.execute(statement)).mappings().all()
        assert now is not None  # nosec B101 -- SELECT now() always returns one value
        return tuple(verdict for row in rows if (verdict := self._judge(row, now)) is not None)

    async def reap_leases(self) -> tuple[ReapVerdict, ...]:
        statement = self._statements.expired(QueueReapStoreSupport.KNOWN_PHASES)
        async with self._orm.connect() as conn:
            expired = [row["id"] for row in (await conn.execute(statement)).mappings().all()]
        reaped: list[ReapVerdict] = []
        failures: list[str] = []
        for job_id in expired:
            try:
                verdict = await self._reap_one(job_id)
            except Exception as exc:
                # One row is one transaction: this one rolled back, and the rest go on.
                failures.append(f"{job_id}: {type(exc).__name__}: {exc}")
                continue
            if verdict is not None:
                reaped.append(verdict)
        if failures:
            raise LeaseReapIncomplete(tuple(reaped), tuple(failures))
        return tuple(reaped)

    async def _reap_one(self, job_id: UUID) -> ReapVerdict | None:
        async with self._orm.transaction() as conn:
            locked = self._statements.expired_one(job_id)
            row = (await conn.execute(locked)).mappings().first()
            if row is None:
                return None
            now = await conn.scalar(self._statements.now())
            assert now is not None  # nosec B101 -- SELECT now() always returns one value
            verdict = self._judge(row, now)
            if verdict is None:
                return None
            if verdict.action is ReapAction.REQUEUE:
                written = await self._requeue(conn, row["id"])
            else:
                parked = await conn.execute(self._statements.park_leased(row["id"]))
                written = parked.mappings().one()
                request = self._exhausted_gate.request(kind=row["kind"], verdict=verdict)
                await self._raise_gate(conn, row["project_id"], row["id"], request)
            await self._appender.append(
                conn,
                self._drafts.draft(
                    verdict,
                    project_id=row["project_id"],
                    cycle=row["cycle"],
                    phase=Phase(row["phase"]),
                    job_id=row["id"],
                    at=now,
                ),
            )
            # Who held the lease and when it ran out, read before the update cleared them.
            await self._appender.append(
                conn,
                self._job_drafts.lease_expired(
                    JobRepositorySupport.strict_job_rows().to_record(dict(written)),
                    expired_owner=row["lease_owner"],
                    expired_at=row["lease_expires_at"],
                ),
            )
            if verdict.action is ReapAction.REQUEUE:
                await self._redispatch(conn, written)
            return verdict

    async def _requeue(self, conn: Any, job_id: UUID) -> Mapping[Any, Any]:
        """Re-ready the row. Returns the row as written."""
        statement = self._statements.requeue(job_id)
        row: Mapping[Any, Any] | None = (await conn.execute(statement)).mappings().first()
        assert row is not None  # nosec B101 -- locked by the caller's transaction
        return row

    async def _redispatch(self, conn: Any, row: Mapping[Any, Any]) -> None:
        """The next dispatch of a re-readied row that was dispatched before, written after
        the events that caused it, on the same transaction."""
        if row["dispatch_seq"] == 0:
            return
        await self._writer.write(
            conn,
            JobDispatch(
                job_id=row["id"],
                project_id=row["project_id"],
                dispatch_seq=row["dispatch_seq"],
                kind=row["kind"],
                not_before=row["run_after"],
            ),
        )

    def _judge(self, row: Mapping[Any, Any], now: datetime) -> ReapVerdict | None:
        return self._policy.judge_held(
            HeldWork(
                subject=str(row["id"]),
                queue=f"job:{row['project_id']}",
                deadline_at=row["lease_expires_at"],
                attempts=row["attempts"],
                attempt_limit=row["max_attempts"],
                holder=HolderState.UNKNOWN,
            ),
            now=now,
            thresholds=self._thresholds,
        )

    async def ready_depths(self) -> tuple[tuple[UUID, QueueDepth], ...]:
        statement = self._statements.ready(QueueReapStoreSupport.KNOWN_PHASES)
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(
            (
                row["project_id"],
                QueueDepth(
                    queue=f"job:{row['project_id']}",
                    ready=row["ready"],
                    unacked=0,
                    consumers=None,
                    oldest_ready_age_seconds=max(
                        0.0, (row["observed_at"] - row["since"]).total_seconds()
                    ),
                    source=ReapSource.JOB_QUEUE,
                ),
            )
            for row in rows
        )

    async def parked_count(self, queue: str) -> int:
        statement = self._statements.parked_count(BusDeadLetterHandler.BUS_DEAD_LETTER_KIND, queue)
        async with self._orm.connect() as conn:
            return int(await conn.scalar(statement) or 0)

    async def park_dead_letter(
        self, project_id: UUID, item: DeadLetter, verdict: ReapVerdict, *, origin_owned: bool
    ) -> UUID | None:
        payload = self._dead_letter_payload(item, origin_owned=origin_owned)
        key = "bus.dead_letter:" + hashlib.sha256(item.identity.encode("utf-8")).hexdigest()
        async with self._project(project_id) as (conn, cycle, phase, now):
            # One dead letter is one decision, whichever project's worker read it first:
            # the park is keyed across projects, under a lock on the key (finding 9).
            await conn.execute(self._statements.lock_key(key))
            parked = self._statements.parked_anywhere(
                BusDeadLetterHandler.BUS_DEAD_LETTER_KIND, key
            )
            if await conn.scalar(parked) is not None:
                return None
            job_id: UUID | None = await conn.scalar(
                self._statements.park_dead_letter(
                    {
                        "project_id": project_id,
                        "cycle": cycle,
                        "phase": phase.value,
                        "kind": BusDeadLetterHandler.BUS_DEAD_LETTER_KIND,
                        "idempotency_key": key,
                        "payload": payload,
                    }
                )
            )
            if job_id is None:  # pragma: no cover - the lock above makes this unreachable
                return None
            await self._raise_gate(
                conn, project_id, job_id, self._dead_letter_gate.request(payload)
            )
            await self._appender.append(
                conn,
                self._drafts.draft(
                    verdict,
                    project_id=project_id,
                    cycle=cycle,
                    phase=phase,
                    job_id=job_id,
                    at=now,
                    provenance=Provenance.UNTRUSTED,
                ),
            )
            return job_id

    async def record_sighting(self, project_id: UUID, verdict: ReapVerdict) -> bool:
        async with self._project(project_id) as (conn, cycle, phase, now):
            if await self._latest(conn, verdict) == ReapAction.SURFACE.value:
                return False
            await self._append(conn, verdict, project_id, cycle, phase, now)
            return True

    async def open_sightings(self) -> tuple[tuple[UUID, ReapVerdict], ...]:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, None)
            rows = (await conn.execute(self._statements.open_sightings(events))).mappings().all()
        opened: list[tuple[UUID, ReapVerdict]] = []
        for row in rows:
            try:
                opened.append((row["project_id"], ReapVerdict.from_payload(row["payload"])))
            except ValueError:
                continue  # not a payload any vibey wrote as a sighting; nothing to close
        return tuple(opened)

    async def record_cleared(self, project_id: UUID, verdict: ReapVerdict) -> bool:
        async with self._project(project_id) as (conn, cycle, phase, now):
            if await self._latest(conn, verdict) != ReapAction.SURFACE.value:
                return False
            await self._append(conn, verdict.cleared(), project_id, cycle, phase, now)
            return True

    async def _latest(self, conn: Any, verdict: ReapVerdict) -> str | None:
        """The sighting's latest record, read under a lock on its key, so two processes
        deciding at once decide one after the other."""
        key = "vibey.queue_reap:" + "\x1f".join(verdict.sighting)
        await conn.execute(self._statements.lock_key(key))
        # Every project: a broker sighting is keyed by what it names, not by a project.
        events = await self._tiered.events(conn, None)
        latest: str | None = await conn.scalar(
            self._statements.latest_sighting(events, verdict.sighting)
        )
        return latest

    async def _append(
        self,
        conn: Any,
        verdict: ReapVerdict,
        project_id: UUID,
        cycle: int,
        phase: Phase,
        now: datetime,
    ) -> None:
        # What the broker names -- a queue, a message's headers -- is not vibey's word.
        provenance = (
            Provenance.TRUSTED if verdict.source is ReapSource.JOB_QUEUE else Provenance.UNTRUSTED
        )
        await self._appender.append(
            conn,
            self._drafts.draft(
                verdict,
                project_id=project_id,
                cycle=cycle,
                phase=phase,
                job_id=None,
                at=now,
                provenance=provenance,
            ),
        )

    @asynccontextmanager
    async def _project(self, project_id: UUID) -> AsyncIterator[tuple[Any, int, Phase, datetime]]:
        """One transaction, and the project's current cycle and phase to file under."""
        async with self._orm.transaction() as conn:
            current = self._statements.project(project_id)
            row = (await conn.execute(current)).mappings().first()
            if row is None:
                raise LookupError(f"no project {project_id} to record a reap under")
            now = await conn.scalar(self._statements.now())
            assert now is not None  # nosec B101 -- SELECT now() always returns one value
            yield conn, row["cycle"], Phase(row["phase"]), now

    async def _raise_gate(
        self, conn: Any, project_id: UUID, job_id: UUID, request: HumanGateRequest
    ) -> None:
        gate_id = await conn.scalar(
            self._statements.raise_gate(
                {
                    "project_id": project_id,
                    "job_id": job_id,
                    "kind": request.kind,
                    "prompt": request.prompt,
                    "options": list(request.options),
                    "default_answer": request.default_answer,
                    "timeout_at": request.timeout_at,
                }
            )
        )
        await conn.execute(self._dispatches.gate_raised(gate_id))

    @staticmethod
    def _dead_letter_payload(item: DeadLetter, *, origin_owned: bool) -> dict[str, object]:
        body = item.payload_object()
        payload: dict[str, object] = {
            "origin_owned": origin_owned,
            "queue": item.queue,
            "origin_queue": item.origin_queue,
            "reason": item.reason,
            "identity": item.identity,
            "first_death_at": item.first_death_at,
            "truncated": item.truncated,
            "payload": body,
        }
        if body is None:
            # Kept as text only when it is not a replayable object, so a person can
            # still read what died.
            payload["body"] = item.body
        return payload
