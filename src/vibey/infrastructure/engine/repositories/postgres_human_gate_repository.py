# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import ColumnElement, Select, Update, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.application.engine.contracts.gate_answer_outcome import GateAnswerOutcome
from vibey.application.engine.contracts.human_gate_record import HumanGateRecord
from vibey.application.engine.contracts.human_gate_request import HumanGateRequest
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.services.defect import Defect
from vibey.domain.engine.services.interfaces.defect_answer_policy_interface import (
    DefectAnswerPolicyInterface,
)
from vibey.domain.engine.services.job import Job
from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.human_gate_repository_support import (
    HumanGateRepositorySupport,
)
from vibey.infrastructure.engine.repositories.human_gate_row_mapper import HumanGateRowMapper
from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.human_gate_row_mapper_interface import (
    HumanGateRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_human_gate_repository_interface import (
    PostgresHumanGateRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.orm_tables import OrmTables
from vibey.infrastructure.engine.repositories.project_repository import ProjectRepository
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.gate_answered_draft_builder_interface import (
    GateAnsweredDraftBuilderInterface,
)


class PostgresHumanGateRepository(PostgresHumanGateRepositoryInterface):
    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        drafts: GateAnsweredDraftBuilderInterface | None = None,
        job_drafts: JobEventDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
        defect_answers: DefectAnswerPolicyInterface = Defect.defect_answers(),
        telemetry: RepositoryTelemetryInterface | None = None,
        gate_rows: HumanGateRowMapperInterface | None = None,
        dispatch_writer: DispatchOutboxWriterInterface | None = None,
    ) -> None:
        if drafts is None:
            drafts = HumanGateRepositorySupport.gate_answered_drafts()
        self._orm = orm
        # The RabbitMQ backend's: an answer that re-readies a job also dispatches it.
        self._dispatch_writer = dispatch_writer
        tables = OrmTables()
        self._gates = tables.table("human_gate")
        self._jobs = tables.table("job")
        self._projects = tables.table("project")
        self._gate_rows = HumanGateRowMapper() if gate_rows is None else gate_rows
        # Reports each gate raised and answered (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry
        self._drafts = drafts
        self._job_drafts = job_drafts if job_drafts is not None else JobEventDraftBuilder()
        self._appender = appender
        self._rows = rows
        self._defect_answers = defect_answers

    async def raise_gate(
        self, project_id: UUID, job_id: UUID | None, request: HumanGateRequest
    ) -> HumanGateRecord:
        gates = self._gates
        statement = (
            insert(gates)
            .values(
                project_id=project_id,
                job_id=job_id,
                kind=request.kind,
                prompt=request.prompt,
                options=list(request.options),
                default_answer=request.default_answer,
                timeout_at=request.timeout_at,
            )
            .returning(*gates.c)
        )
        async with self._orm.transaction() as conn:
            row = dict((await conn.execute(statement)).mappings().one())
            await conn.execute(select(func.pg_notify("vibey_gate_raised", str(row["gate_id"]))))
        self._report(project_id, request.kind, "raised")
        return self._gate_rows.read(row)

    async def answer(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None = None,
        request_id: str | None = None,
    ) -> HumanGateRecord:
        outcome = await self.answer_once(
            gate_id,
            answer=answer,
            answered_by=answered_by,
            account=account,
            request_id=request_id if request_id is not None else str(uuid4()),
        )
        return outcome.record

    def _report(self, project_id: UUID, kind: str, outcome: str) -> None:
        if self._telemetry is not None:
            self._telemetry.record_gate(project_id, kind, outcome)

    async def answer_once(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None,
        request_id: str,
    ) -> GateAnswerOutcome:
        outcome = await self._answer_once(
            gate_id, answer=answer, answered_by=answered_by, account=account, request_id=request_id
        )
        # Only an answer that returned is reported: a refused one raised above this line.
        self._report(
            outcome.record.project_id,
            outcome.record.kind,
            "replayed" if outcome.replayed else "answered",
        )
        return outcome

    async def _answer_once(
        self,
        gate_id: UUID,
        *,
        answer: Mapping[str, object],
        answered_by: str,
        account: str | None,
        request_id: str,
    ) -> GateAnswerOutcome:
        # Round-tripped through JSON, so the answer compared with a stored one is the
        # answer as stored: `(1, 2)` and `[1, 2]` are the same answer once written.
        given = json.loads(json.dumps(dict(answer)))
        gates = self._gates
        compare_and_set = (
            update(gates)
            .where(gates.c["gate_id"] == gate_id, gates.c["answered_at"].is_(None))
            .values(
                answer=given,
                answered_at=func.now(),
                answered_by=answered_by,
                answer_request_id=request_id,
            )
            .returning(*gates.c)
        )
        async with self._orm.transaction() as conn:
            row = (await conn.execute(compare_and_set)).mappings().first()
            if row is None:
                stored = (await conn.execute(self._by_id(gate_id))).mappings().first()
                return self._settled(gate_id, stored, given=given, request_id=request_id)
            gate = self._gate_rows.read(row)
            await self._record(conn, gate, account=account, at=row["answered_at"])
            if gate.job_id is not None:
                if self._defect_answers.abandons(gate.kind, gate.answer):
                    await conn.execute(self._leave_waiting(gate.job_id, state="cancelled"))
                else:
                    await self._release(conn, gate, gate.job_id)
                    await conn.execute(
                        select(func.pg_notify("vibey_job_ready", str(gate.project_id)))
                    )
            return GateAnswerOutcome(record=gate)

    async def _release(self, conn: AsyncConnection, gate: HumanGateRecord, job_id: UUID) -> None:
        """Make the parked job ready and ledger the release, in the answer's transaction;
        with a dispatch writer, start a new dispatch episode in it too.

        A job no longer parked on the gate matches no row: no event, no dispatch."""
        jobs = self._jobs
        ready = self._leave_waiting(job_id, state="ready").values(
            run_after=func.greatest(jobs.c["run_after"], func.now())
        )
        if self._dispatch_writer is not None:
            ready = ready.values(dispatch_seq=jobs.c["dispatch_seq"] + 1, dispatched_at=None)
        row = (await conn.execute(ready.returning(*jobs.c))).mappings().first()
        if row is None:
            return
        draft = self._job_drafts.released(
            JobRepositorySupport.strict_job_rows().to_record(dict(row)),
            gate_id=gate.gate_id,
            gate_kind=gate.kind,
            answered_by=gate.answered_by,
        )
        await self._appender.append(conn, draft)
        if self._dispatch_writer is not None:
            await self._dispatch_writer.write(
                conn,
                JobDispatch(
                    row["id"],
                    row["project_id"],
                    int(row["dispatch_seq"]),
                    str(row["kind"]),
                    row["run_after"],
                ),
            )

    def _leave_waiting(self, job_id: UUID, *, state: str) -> Update:
        """The gate's job moves only while it is still parked on the gate."""
        jobs = self._jobs
        return (
            update(jobs)
            .where(jobs.c["id"] == job_id, jobs.c["state"] == "awaiting_human")
            .values(state=state, updated_at=func.now())
        )

    def _by_id(self, gate_id: UUID) -> Select[Any]:
        return select(self._gates).where(self._gates.c["gate_id"] == gate_id)

    async def _record(
        self,
        conn: AsyncConnection,
        gate: HumanGateRecord,
        *,
        account: str | None,
        at: datetime,
    ) -> None:
        # The gate's foreign key holds the project row for as long as this transaction
        # holds the gate's, so the project is there to be read.
        statement = select(self._projects).where(self._projects.c["id"] == gate.project_id)
        found = (await conn.execute(statement)).mappings().first()
        project_row = HumanGateRepositorySupport._require(
            None if found is None else dict(found),
            context=f"answer: no project {gate.project_id}",
        )
        project = self._rows.to_record(project_row)
        await self._appender.append(conn, self._drafts.build(project, gate, account=account, at=at))

    def _settled(
        self,
        gate_id: UUID,
        stored: Mapping[str, Any] | None,
        *,
        given: Mapping[str, object],
        request_id: str,
    ) -> GateAnswerOutcome:
        """The gate was not open: a replay of this request, or a refusal."""
        if stored is None:
            raise UnknownGate(f"no gate {gate_id}")
        gate = self._gate_rows.read(stored)
        same_request = gate.answer_request_id == request_id
        # Compared as canonical JSON, not Python equality, where `True == 1 == 1.0`: an
        # answer is a replay only when it is the same document.
        same_answer = HumanGateRepositorySupport._canonical(
            gate.answer
        ) == HumanGateRepositorySupport._canonical(given)
        if same_request and same_answer:
            return GateAnswerOutcome(record=gate, replayed=True)
        raise GateAlreadyAnswered(
            gate_id,
            answered_by=gate.answered_by,
            answered_at=gate.answered_at,
            same_request=same_request,
        )

    async def get(self, gate_id: UUID) -> HumanGateRecord | None:
        async with self._orm.connect() as conn:
            row = (await conn.execute(self._by_id(gate_id))).mappings().first()
        return None if row is None else self._gate_rows.read(row)

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        return await self._open(self._gates.c["project_id"] == project_id)

    async def open_all(self) -> tuple[HumanGateRecord, ...]:
        return await self._open()

    async def _open(self, *clauses: ColumnElement[bool]) -> tuple[HumanGateRecord, ...]:
        gates = self._gates
        statement = (
            select(gates)
            .where(gates.c["answered_at"].is_(None), *clauses)
            .order_by(gates.c["raised_at"].asc(), gates.c["gate_id"].asc())
        )
        async with self._orm.connect() as conn:
            rows = (await conn.execute(statement)).mappings().all()
        return tuple(self._gate_rows.read(row) for row in rows)

    async def latest_for_job(
        self, job_id: UUID, *, include_queue_gates: bool = False
    ) -> HumanGateRecord | None:
        gates = self._gates
        statement = (
            select(gates)
            .where(gates.c["job_id"] == job_id)
            .order_by(gates.c["raised_at"].desc(), gates.c["gate_id"].desc())
            .limit(1)
        )
        if not include_queue_gates:
            statement = statement.where(gates.c["kind"].not_in(sorted(Job.QUEUE_GATE_KINDS)))
        async with self._orm.connect() as conn:
            row = (await conn.execute(statement)).mappings().first()
        return None if row is None else self._gate_rows.read(row)
