# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.engine.repositories.interfaces.job_failure_history_support_interface import (
    JobFailureHistorySupportInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.repositories.job_failed_draft_builder import (
        JobFailedDraftBuilder,
    )


class JobFailureHistorySupport(JobFailureHistorySupportInterface):
    """A job's failures on the ledger: one `JobFailed` event per failed run of its handler.

    The worker records each failure's signature (domain/defect.py) and, before offering an
    exhausted job more attempts, reads the last few back. Each record is one run: a worker
    that dies after recording and before settling leaves a record of a run that did fail, and
    the job's next claim is another run with its own. So there is nothing to de-duplicate; the
    records are read newest first by the ledger's own order (`seq`), never by a timestamp.

    The event is filed under the job's own cycle and phase, with the job's id and no engine,
    and is `trusted`: vibey's own observation that the run failed. Its `detail` quotes what the
    handler raised and is redacted on append like every payload
    (`ConnectionEventAppender`); `JobFailed` is withheld from publication whole.

    Declared by `interfaces/job_failure_history_interface.py` (ADR-0016).
    """

    DETAIL_LIMIT: Final = 4_000

    """How much of a failure's own text the record keeps. The signature covers all of it."""

    _RECENT: Final = """
SELECT payload FROM event
WHERE project_id = $1 AND kind = $2 AND job_id = $3
ORDER BY seq DESC
LIMIT $4
"""

    @classmethod
    @functools.cache
    def job_failed_drafts(cls) -> JobFailedDraftBuilder:
        from vibey.infrastructure.engine.repositories.job_failed_draft_builder import (
            JobFailedDraftBuilder,
        )

        return JobFailedDraftBuilder()
