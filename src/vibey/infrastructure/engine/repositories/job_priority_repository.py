# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

import asyncpg

from vibey.infrastructure.engine.repositories.interfaces.job_priority_repository_interface import (
    JobPriorityRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.priority_event_draft_builder import (
    PriorityEventDraftBuilder,
)

type _Connection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


class JobPriorityRepository(JobPriorityRepositoryInterface):
    """Postgres-backed queue priority (ADR-0054): bump, un-bump, refuse, and list.

    Every change is one transaction that:

    1. takes a transaction-scoped advisory lock on the project, so two reorders of one
       project never interleave -- an un-bump's "does any other bumped job still need this?"
       is then a question about a queue nobody else is reordering;
    2. finds the rows the change can reach -- a bump's dependency closure, which stops at
       finished rows; an un-bump's bumped jobs -- and locks them `FOR NO KEY UPDATE` in id
       order. `NO KEY` because only `bump_seq` and `bump_named` change: an enqueue naming one
       of these jobs as a dependency takes `KEY SHARE` on it, which this lock never blocks;
    3. reads each row's state only once its lock is held, so a row that finished while the
       closure was being found is judged as finished;
    4. asks the pure planner what to move, writes it, and appends the request's event on
       the same connection -- whether it moved something or nothing.

    A worker's claim takes its row `FOR UPDATE SKIP LOCKED`, which conflicts with these locks,
    so the claim passes over a row a reorder holds and takes the next. A reorder that meets a
    row a claim holds waits for the claim to commit, then sees the job running and moves it
    without touching the lease. Should the database still abort a reorder to break a lock
    cycle -- with the reaper's multi-row update, say -- it surfaces as `ReorderConflict`, a
    clean refusal the caller records, never a traceback: nothing moved, and a retry is safe.
    """

    _DEPENDENCY_CLOSURE: Final = """
WITH RECURSIVE closure(id) AS (
    SELECT j.id FROM job j WHERE j.id = $1 AND j.project_id = $2
  UNION
    SELECT d.depends_on_job_id
    FROM closure c
    JOIN job cj ON cj.id = c.id
    JOIN job_dependency d ON d.job_id = c.id
    WHERE cj.state NOT IN ('succeeded', 'failed', 'cancelled')
)
SELECT id FROM closure
"""

    _LOCK_CLOSURE: Final = """
SELECT id, phase, state, priority, run_after, bump_seq, bump_named FROM job
WHERE id = ANY($1::uuid[])
   OR (project_id = $2 AND bump_seq IS NOT NULL
       AND state NOT IN ('succeeded', 'failed', 'cancelled'))
ORDER BY id
FOR NO KEY UPDATE
"""

    _LOCK_BUMPED: Final = """
SELECT id, phase, state, priority, run_after, bump_seq, bump_named FROM job
WHERE project_id = $2
  AND (id = $1 OR (bump_seq IS NOT NULL AND state NOT IN ('succeeded', 'failed', 'cancelled')))
ORDER BY id
FOR NO KEY UPDATE
"""

    _UNFINISHED: Final = """
SELECT id, phase, state, priority, run_after, bump_seq, bump_named FROM job
WHERE project_id = $1 AND state NOT IN ('succeeded', 'failed', 'cancelled') AND NOT (id = ANY($2::uuid[]))
"""

    _EDGES: Final = """
SELECT job_id, depends_on_job_id FROM job_dependency
WHERE job_id = ANY($1::uuid[]) AND depends_on_job_id = ANY($1::uuid[])
"""

    _QUEUE: Final = """
SELECT j.*,
       ARRAY(
           SELECT d.depends_on_job_id FROM job_dependency d
           JOIN job p ON p.id = d.depends_on_job_id
           WHERE d.job_id = j.id AND p.state <> 'succeeded'
           ORDER BY d.depends_on_job_id
       ) AS waiting_on
FROM job j
WHERE j.project_id = $1 AND j.state NOT IN ('succeeded', 'failed', 'cancelled')
ORDER BY (j.state = 'leased') DESC, j.bump_seq ASC NULLS LAST, j.priority DESC,
         j.run_after ASC, j.id ASC
"""

    @classmethod
    @functools.cache
    def priority_event_drafts(cls) -> PriorityEventDraftBuilder:
        return PriorityEventDraftBuilder()

    """The builder every priority write shares. Stateless, so one instance serves."""
