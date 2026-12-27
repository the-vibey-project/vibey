# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from sqlalchemy.ext.asyncio import AsyncConnection

from vibey.domain.engine.services.job_dispatch import JobDispatch
from vibey.infrastructure.bootstrap.repositories.async_outbox import AsyncOutbox
from vibey.infrastructure.engine.repositories.interfaces.dispatch_outbox_writer_interface import (
    DispatchOutboxWriterInterface,
)


class DispatchOutboxWriter(DispatchOutboxWriterInterface):
    """Writes one dispatch to `job_outbox` on the caller's connection, so it commits with
    the job change that caused it. The relay publishes it later; this never does."""

    async def write(
        self, conn: AsyncConnection, dispatch: JobDispatch, *, key_suffix: str = ""
    ) -> bool:
        """Whether a row was inserted: one per job and generation."""
        outbox = AsyncOutbox(conn, table="job_outbox", track_claims=True)
        return await outbox.enqueue(
            f"dispatch:{dispatch.job_id}:{dispatch.dispatch_seq}{key_suffix}",
            JobDispatch.job_dispatch_codec().encode(dispatch),
        )
