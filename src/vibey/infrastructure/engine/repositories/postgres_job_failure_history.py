# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from sqlalchemy import func, select

from vibey.application.engine.contracts.job_record import JobRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.failure_signature import FailureSignature
from vibey.infrastructure.engine.repositories.interfaces.postgres_job_failure_history_interface import (
    PostgresJobFailureHistoryInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.tiered_event_table_interface import (
    TieredEventTableInterface,
)
from vibey.infrastructure.engine.repositories.job_failure_history_support import (
    JobFailureHistorySupport,
)
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.tiered_event_table import TieredEventTable
from vibey.infrastructure.engine.services.interfaces.event_appender_interface import (
    EventAppenderInterface,
)
from vibey.infrastructure.engine.services.interfaces.job_failed_draft_builder_interface import (
    JobFailedDraftBuilderInterface,
)


class PostgresJobFailureHistory(PostgresJobFailureHistoryInterface):
    """Records a job's failures and reads its most recent ones back."""

    def __init__(
        self,
        orm: PostgresOrmInterface,
        *,
        drafts: JobFailedDraftBuilderInterface | None = None,
        appender: EventAppenderInterface = LedgerRepository.default_event_appender(),
        tiered: TieredEventTableInterface | None = None,
    ) -> None:
        if drafts is None:
            drafts = JobFailureHistorySupport.job_failed_drafts()
        self._orm = orm
        self._drafts = drafts
        self._appender = appender
        self._tiered = tiered or TieredEventTable()

    async def record(self, job: JobRecord, signature: FailureSignature, *, detail: str) -> None:
        if not isinstance(job.phase, Phase):
            # The claim never hands out a job whose phase this vibey does not know
            # (vibey#287), so nothing reaches here with one; writers stay strict anyway.
            raise ValueError(f"job {job.id} is in phase {job.phase.value!r}, unknown here")
        async with self._orm.transaction() as conn:
            now = await conn.scalar(select(func.now()))
            await self._appender.append(
                conn, self._drafts.draft(job, signature, detail=detail, phase=job.phase, at=now)
            )

    async def recent(self, job: JobRecord, *, limit: int) -> tuple[FailureSignature, ...]:
        async with self._orm.connect() as conn:
            events = await self._tiered.events(conn, job.project_id)
            statement = (
                select(events.c["payload"])
                .where(
                    events.c["project_id"] == job.project_id,
                    events.c["kind"] == EventKind.JOB_FAILED.value,
                    events.c["job_id"] == job.id,
                )
                .order_by(events.c["seq"].desc())
                .limit(limit)
            )
            payloads = (await conn.scalars(statement)).all()
        found: list[FailureSignature] = []
        for payload in payloads:
            signature = FailureSignature.from_payload(payload)
            if signature is not None:
                found.append(signature)
        return tuple(found)
