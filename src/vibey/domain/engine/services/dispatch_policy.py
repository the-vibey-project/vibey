# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools

from vibey.domain.engine.services.dispatch_miss_policy import DispatchMissPolicy
from vibey.domain.engine.services.interfaces.dispatch_policy_interface import (
    DispatchPolicyInterface,
)


class DispatchPolicy(DispatchPolicyInterface):
    """What a dispatch that could not be claimed means (ADR-0044 section 5, sub-doctrine 8.b).

    In the RabbitMQ backend a worker takes a delivery, then claims its row with a fenced
    compare-and-set. When that claim misses, the worker must choose: drop the message (it is stale,
    terminal, parked, or blocked behind a dependency whose release will dispatch it again) or re-delay
    it (a live lease holds it, or it is not due yet). Wrong either way loses a job or spins it forever,
    so the choice is a pure function of a snapshot of the row. `now` is an argument, never a clock.

    Reading the snapshot is the database's job, and acting on the decision is the worker's.
    """

    @classmethod
    @functools.cache
    def dispatch_miss_policy(cls) -> DispatchMissPolicy:
        return DispatchMissPolicy()

    """Stateless, so one instance serves every worker."""
