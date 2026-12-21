# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

from vibey.domain.engine.models.phase import Phase
from vibey.infrastructure.engine.repositories.interfaces.job_repository_support_interface import (
    JobRepositorySupportInterface,
)
from vibey.infrastructure.engine.repositories.job_row_mapper import JobRowMapper


class JobRepositorySupport(JobRepositorySupportInterface):
    """Postgres-backed JobRepository: the durable, crash-safe work queue.
    Every method here is a thin, faithful translation of the SQL in
    docs/plans/data-model.md section 3.4 -- no cleverness, so the queue's
    correctness rests on Postgres's guarantees, not ours."""

    @classmethod
    @functools.cache
    def job_rows(cls) -> JobRowMapper:
        return JobRowMapper(lenient=True)

    """The forward-compatible reading: `vibey queue list` and the priority store."""

    @classmethod
    @functools.cache
    def strict_job_rows(cls) -> JobRowMapper:
        return JobRowMapper(lenient=False)

    """The strict reading every `PostgresJobRepository` read -- the worker path -- takes."""

    KNOWN_PHASES: Final = tuple(phase.value for phase in Phase)

    """The phases this vibey can run. The claim selects only these (vibey#287)."""

    _CLAIMABLE: Final = """
    j.state = 'ready'
    AND j.run_after <= now()
    AND j.phase::text = ANY($1::text[])
    AND NOT EXISTS (
        SELECT 1 FROM project pr WHERE pr.id = j.project_id AND pr.phase = 'abandoned'
    )
    AND NOT EXISTS (
        SELECT 1 FROM job_dependency d
        JOIN job p ON p.id = d.depends_on_job_id
        WHERE d.job_id = j.id AND p.state <> 'succeeded'
    )
"""

    _CLAIM_ORDER: Final = "j.bump_seq ASC NULLS LAST, j.priority DESC, j.run_after ASC, j.id ASC"

    @staticmethod
    def _rowcount(command_tag: str) -> int:
        # asyncpg command tags look like "UPDATE 3" or "INSERT 0 1".
        return int(command_tag.rsplit(" ", 1)[-1])
