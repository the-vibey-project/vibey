# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping
from datetime import datetime
from uuid import UUID, uuid4

import asyncpg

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
from vibey.infrastructure.engine.models.project_row_mapper import (
    ProjectRowMapper,
)
from vibey.infrastructure.engine.repositories.human_gate_repository_support import (
    HumanGateRepositorySupport,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_human_gate_repository_interface import (
    PostgresHumanGateRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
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
        pool: asyncpg.Pool,
        *,
        drafts: GateAnsweredDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        rows: ProjectRowMapper = ProjectRepository.project_rows(),
        defect_answers: DefectAnswerPolicyInterface = Defect.defect_answers(),
        telemetry: RepositoryTelemetryInterface | None = None,
    ) -> None:
        if drafts is None:
            drafts = HumanGateRepositorySupport.gate_answered_drafts()
        self._pool = pool
        # Reports each gate raised and answered (`[telemetry.otlp]`); None reports nothing.
        self._telemetry = telemetry
        self._drafts = drafts
        self._appender = appender
        self._rows = rows
        self._defect_answers = defect_answers

    async def raise_gate(
        self, project_id: UUID, job_id: UUID | None, request: HumanGateRequest
    ) -> HumanGateRecord:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO human_gate (
                    project_id, job_id, kind, prompt, options, default_answer, timeout_at
                ) VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7)
                RETURNING *
                """,
                project_id,
                job_id,
                request.kind,
                request.prompt,
                json.dumps(list(request.options)),
                request.default_answer,
                request.timeout_at,
            )
            row = HumanGateRepositorySupport._require(row, context="raise_gate insert")
            await conn.execute(f"NOTIFY vibey_gate_raised, '{row['gate_id']}'")
        self._report(project_id, request.kind, "raised")
        return HumanGateRepositorySupport._row_to_record(row)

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
        async with self._pool.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                HumanGateRepositorySupport._ANSWER_ONCE,
                gate_id,
                json.dumps(given),
                answered_by,
                request_id,
            )
            if row is None:
                stored = await conn.fetchrow("SELECT * FROM human_gate WHERE gate_id = $1", gate_id)
                return self._settled(gate_id, stored, given=given, request_id=request_id)
            gate = HumanGateRepositorySupport._row_to_record(row)
            await self._record(conn, gate, account=account, at=row["answered_at"])
            if gate.job_id is not None:
                if self._defect_answers.abandons(gate.kind, gate.answer):
                    await conn.execute(HumanGateRepositorySupport._CANCEL, gate.job_id)
                else:
                    await conn.execute(HumanGateRepositorySupport._READY, gate.job_id)
                    await conn.execute(f"NOTIFY vibey_job_ready, '{gate.project_id}'")
            return GateAnswerOutcome(record=gate)

    async def _record(
        self,
        conn: asyncpg.Connection,
        gate: HumanGateRecord,
        *,
        account: str | None,
        at: datetime,
    ) -> None:
        # The gate's foreign key holds the project row for as long as this transaction
        # holds the gate's, so the project is there to be read.
        project_row = HumanGateRepositorySupport._require(
            await conn.fetchrow(HumanGateRepositorySupport._PROJECT, gate.project_id),
            context=f"answer: no project {gate.project_id}",
        )
        project = self._rows.to_record(project_row)
        await self._appender.append(conn, self._drafts.build(project, gate, account=account, at=at))

    @staticmethod
    def _settled(
        gate_id: UUID,
        stored: asyncpg.Record | None,
        *,
        given: Mapping[str, object],
        request_id: str,
    ) -> GateAnswerOutcome:
        """The gate was not open: a replay of this request, or a refusal."""
        if stored is None:
            raise UnknownGate(f"no gate {gate_id}")
        gate = HumanGateRepositorySupport._row_to_record(stored)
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
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM human_gate WHERE gate_id = $1", gate_id)
            return HumanGateRepositorySupport._row_to_record(row) if row is not None else None

    async def open_for_project(self, project_id: UUID) -> tuple[HumanGateRecord, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM human_gate
                WHERE project_id = $1 AND answered_at IS NULL
                ORDER BY raised_at ASC, gate_id ASC
                """,
                project_id,
            )
            return tuple(HumanGateRepositorySupport._row_to_record(r) for r in rows)

    async def open_all(self) -> tuple[HumanGateRecord, ...]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM human_gate
                WHERE answered_at IS NULL
                ORDER BY raised_at ASC, gate_id ASC
                """
            )
            return tuple(HumanGateRepositorySupport._row_to_record(r) for r in rows)

    async def latest_for_job(
        self, job_id: UUID, *, include_queue_gates: bool = False
    ) -> HumanGateRecord | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT * FROM human_gate
                WHERE job_id = $1 AND ($2 OR kind <> ALL($3::text[]))
                ORDER BY raised_at DESC, gate_id DESC
                LIMIT 1
                """,
                job_id,
                include_queue_gates,
                sorted(Job.QUEUE_GATE_KINDS),
            )
            return HumanGateRepositorySupport._row_to_record(row) if row is not None else None
