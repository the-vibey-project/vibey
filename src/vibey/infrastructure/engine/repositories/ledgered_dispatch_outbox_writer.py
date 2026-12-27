# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.engine.repositories.connection_event_appender import (
    ConnectionEventAppender,
)
from vibey.infrastructure.engine.repositories.interfaces.connection_event_appender_interface import (
    ConnectionEventAppenderInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_event_draft_builder_interface import (
    JobEventDraftBuilderInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_row_mapper_interface import (
    JobRowMapperInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.job_statements_interface import (
    JobStatementsInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.ledgered_dispatch_outbox_writer_interface import (
    LedgeredDispatchOutboxWriterInterface,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder
from vibey.infrastructure.engine.repositories.job_repository_support import JobRepositorySupport
from vibey.infrastructure.engine.repositories.job_statements import JobStatements


class LedgeredDispatchOutboxWriter(LedgeredDispatchOutboxWriterInterface):
    """Decorates the one seam every dispatch path writes through, so each dispatch is
    ledgered in the transaction that caused it (sub-doctrine 7.c).

    A duplicate outbox key writes no row and so appends no event: idempotent under
    replay."""

    def __init__(
        self,
        inner: DispatchOutboxWriterInterface,
        *,
        events: ConnectionEventAppenderInterface | None = None,
        drafts: JobEventDraftBuilderInterface | None = None,
        rows: JobRowMapperInterface | None = None,
        statements: JobStatementsInterface | None = None,
    ) -> None:
        self._inner = inner
        self._events = ConnectionEventAppender() if events is None else events
        self._drafts = JobEventDraftBuilder() if drafts is None else drafts
        self._rows = JobRepositorySupport.strict_job_rows() if rows is None else rows
        self._statements = JobStatements() if statements is None else statements

    async def write(
        self, conn: AsyncConnection, dispatch: JobDispatch, *, key_suffix: str = ""
    ) -> bool:
        if not await self._inner.write(conn, dispatch, key_suffix=key_suffix):
            return False
        row = (await conn.execute(self._statements.get(dispatch.job_id))).mappings().first()
        if row is None:
            raise LookupError(f"dispatch written for job {dispatch.job_id}, which has no row")
        await self._events.append(
            conn,
            self._drafts.dispatched(
                self._rows.to_record(row),
                dispatch_seq=dispatch.dispatch_seq,
                not_before=dispatch.not_before,
                key=f"dispatch:{dispatch.job_id}:{dispatch.dispatch_seq}{key_suffix}",
            ),
        )
        return True
