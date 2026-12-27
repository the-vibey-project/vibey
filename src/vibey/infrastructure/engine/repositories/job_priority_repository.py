# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.infrastructure.engine.repositories.interfaces.job_priority_repository_interface import (
    JobPriorityRepositoryInterface,
)
from vibey.infrastructure.engine.repositories.priority_event_draft_builder import (
    PriorityEventDraftBuilder,
)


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

    @classmethod
    @functools.cache
    def priority_event_drafts(cls) -> PriorityEventDraftBuilder:
        return PriorityEventDraftBuilder()

    """The builder every priority write shares. Stateless, so one instance serves."""
