# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.services.interfaces.queue_priority_interface import QueuePriorityInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.bump_planner import BumpPlanner
    from vibey.domain.engine.services.claim_order import ClaimOrder
    from vibey.domain.engine.services.unbump_planner import UnbumpPlanner


class QueuePriority(QueuePriorityInterface):
    """Queue priority: who may move a job ahead, and what moves with it (ADR-0054).

    A **bump** puts a job next in line: after whatever is running, behind every job bumped
    before it, ahead of all un-bumped waiting work. The ordering is one nullable column,
    `job.bump_seq`, drawn from a database sequence at the moment of the bump; the claim
    orders `bump_seq ASC NULLS LAST` before everything it ordered by already. A bump
    changes order and nothing else: it never takes a lease from the worker holding it
    (8.c), never shortens a capacity deferral, and never makes a job claimable before its
    dependencies succeed -- which is why it pulls unfinished dependencies forward with it,
    and refuses outright when one of them can never finish.

    The lane is derived (contract item 6): it is exactly the jobs bumped (or enqueued
    prioritised) BY NAME and not since un-bumped, plus all their unfinished transitive
    dependencies, ordered first-in-first-out by when each first entered it. `job.bump_named`
    marks the named ones. Un-bumping a job removes it from the named set, and is refused while
    another named job depends on it; every pulled job the remaining named jobs no longer need
    leaves with it, so no orphan can remain.

    Only the operator, verified as the account that owns the project's reviewed
    configuration, and the sources that configuration declares, may bump (12.h, 12.j).
    Everything here is pure: the snapshot and the caller come in, a plan or a decision
    goes out.
    """

    OPERATOR_SOURCE: Final = "operator"

    """Reserved: never a declarable source name. The operator names no source at all;
the operator is whoever the uid check says it is."""

    MOVABLE_STATES: Final = frozenset(
        {JobState.READY, JobState.LEASED, JobState.AWAITING_HUMAN, JobState.AWAITING_CAPACITY}
    )

    """The states a job can still be claimed from, now or later. A leased job is here:
bumping it takes nothing from the worker holding it, and keeps its place if the
attempt returns it to the queue."""

    FINISHED_STATES: Final = frozenset({JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED})

    @classmethod
    @functools.cache
    def claim_order(cls) -> ClaimOrder:
        from vibey.domain.engine.services.claim_order import ClaimOrder

        return ClaimOrder()

    """The order every reader shares. Stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def bump_planner(cls) -> BumpPlanner:
        from vibey.domain.engine.services.bump_planner import BumpPlanner

        return BumpPlanner()

    @classmethod
    @functools.cache
    def unbump_planner(cls) -> UnbumpPlanner:
        from vibey.domain.engine.services.unbump_planner import UnbumpPlanner

        return UnbumpPlanner()
