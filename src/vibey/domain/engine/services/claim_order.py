# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable
from datetime import datetime
from typing import Final
from uuid import UUID

from vibey.domain.engine.models.queued_job import QueuedJob
from vibey.domain.engine.services.interfaces.claim_order_interface import ClaimOrderInterface


class ClaimOrder(ClaimOrderInterface):
    """The claim query's ORDER BY, as a sort key.

    `bump_seq ASC NULLS LAST, priority DESC, finishing ASC, run_after ASC, id ASC`, where
    `finishing` is 0 for the kinds that finish a built item and 1 for everything else, so an
    item is verified and integrated before another is implemented. A UUID sorts by its
    128-bit integer, which is the byte order Postgres compares `uuid` in, so the key and
    the query agree on every tie (tests/infrastructure/db pins it).
    """

    FINISHING_KINDS: Final = ("build.verify", "build.integrate")

    def rank(self, kind: str) -> int:
        """0 for a job that finishes a built item, 1 for every other."""
        return 0 if kind in ClaimOrder.FINISHING_KINDS else 1

    def key(self, job: QueuedJob) -> tuple[bool, int, int, int, datetime, UUID]:
        return (
            job.bump_seq is None,
            job.bump_seq or 0,
            -job.priority,
            self.rank(job.kind),
            job.run_after,
            job.id,
        )

    def sort(self, jobs: Iterable[QueuedJob]) -> tuple[QueuedJob, ...]:
        return tuple(sorted(jobs, key=self.key))
