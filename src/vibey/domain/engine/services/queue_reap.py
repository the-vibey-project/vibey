# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.queue_reap_interface import QueueReapInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.queue_reap_policy import QueueReapPolicy


class QueueReap(QueueReapInterface):
    """Queue reaping: when queued or held work is stuck, by measurement and never by feel (ADR-0056).

    Everything a queue guards can get stuck in one of five ways, and each is judged here
    against a declared threshold (12.c), so a reap is a gate a number crossed (12.d):

    (a) **A hung handler.** A live holder keeps a piece of work past its deadline: the
        heartbeat that should have pushed the deadline out stopped. ``HUNG_HANDLER``.
    (b) **A holder that is gone.** The work is still held, but whoever held it is not there:
        unacknowledged messages on a queue with no consumer. ``HOLDER_GONE``.
        Where the holder's liveness cannot be told apart from a hang -- a PostgreSQL lease,
        which records only when it runs out -- (a) and (b) are one condition,
        ``LEASE_EXPIRED``, and are answered the same way.
    (c) **A poison message.** The work has been handed out as many times as its limit
        allows and never settled. Handing it out again is the unbounded ladder ADR-0024
        rules out, so it is dead-lettered, or parked where there is no dead-letter queue.
        ``POISON``.
    (d) **Ready work nobody takes.** Work is ready, and has been for longer than the
        declared age, with no consumer to take it. Nothing is moved -- there is nowhere
        better to put it -- but it is surfaced, loudly. ``STALE_READY``.
    (e) **Dead letters.** A dead-letter queue holds work. A reaper never deletes one: each
        becomes a parked job and a ``human_gate`` row, the reason recorded. Work on a queue
        vibey does not own is surfaced instead, and never touched. ``DEAD_LETTERED``.

    Every verdict carries the object, the condition, the measured value, the threshold and
    the action, which is exactly what the ledger records. Nothing here reads a clock: ``now``
    is always an argument, so the same inputs always give the same verdict.

    The names are ``Reap*``, not ``BusReap*``, on purpose: the PostgreSQL job queue is judged
    by the same policy as the broker, so both backends reap identically. The storm's push-lock
    reaper is a different reaper over a different lock; if the two converge, this module's
    ``ReapCondition`` is the vocabulary to converge on.
    """

    DEFAULT_LEASE_GRACE_SECONDS: Final = 0

    DEFAULT_STALE_READY_SECONDS: Final = 900

    DEFAULT_DEAD_LETTER_MIN_DEPTH: Final = 1

    @classmethod
    @functools.cache
    def queue_reap_policy(cls) -> QueueReapPolicy:
        from vibey.domain.engine.services.queue_reap_policy import QueueReapPolicy

        return QueueReapPolicy()

    """The policy everything shares. Stateless, so one instance serves."""
