# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.services.interfaces.claim_order_interface import ClaimOrderInterface


class ClaimOrder(ClaimOrderInterface):
    """The claim query's ORDER BY, as a sort key.

    `bump_seq ASC NULLS LAST, priority DESC, run_after ASC, id ASC`. A UUID sorts by its
    128-bit integer, which is the byte order Postgres compares `uuid` in, so the key and
    the query agree on every tie (tests/infrastructure/db pins it).
    """

    def key(self, job: QueuedJob) -> tuple[bool, int, int, datetime, UUID]:
        return (job.bump_seq is None, job.bump_seq or 0, -job.priority, job.run_after, job.id)

    def sort(self, jobs: Iterable[QueuedJob]) -> tuple[QueuedJob, ...]:
        return tuple(sorted(jobs, key=self.key))
