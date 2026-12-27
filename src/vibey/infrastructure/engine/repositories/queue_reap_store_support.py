# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.infrastructure.engine.repositories.interfaces.queue_reap_store_support_interface import (
    QueueReapStoreSupportInterface,
)
from vibey.infrastructure.engine.repositories.reap_event_draft_builder import ReapEventDraftBuilder


class QueueReapStoreSupport(QueueReapStoreSupportInterface):
    """The PostgreSQL side of queue reaping (ADR-0056).

    **Leases.** An expired lease is judged by `QueueReapPolicy` -- the same judgement the
    broker's held deliveries get, so both backends reap identically. While attempts remain the
    job goes back to `ready`, its attempt already counted by the claim that took it; that is
    the reap vibey always did. Once its attempts are spent it is **parked** with a
    `delivery_exhausted` gate instead: a job that kills its worker on every attempt never
    reaches the worker's own failure path, so without this bound it was re-claimed forever --
    the unbounded ladder ADR-0024 rules out, and the latent gap ADR-0044 §8 names. The park
    refunds one attempt, exactly as the worker's own park does, so each answer buys one more
    delivery.

    Each lease is reaped in a transaction of its own: its row is re-read under a lock (`FOR
    UPDATE SKIP LOCKED`, so two reapers split the work instead of doubling it), judged against
    the database's own `now()`, moved, and its `QueueReaped` event appended on the same
    connection. A reap and its record never part, and a crash leaves neither. One transaction
    per lease, not per pass (#1108 review finding 8): a row that cannot be moved rolls back
    alone and is reported (`LeaseReapIncomplete`) after every other lease was reaped, and no
    transaction ever holds two projects' ledgers, which is what let two concurrent reapers
    deadlock (P4).

    A row whose phase this vibey does not know is left alone: a newer vibey wrote it and a
    newer vibey reaps it (vibey#287), the same rule the claim follows.

    **Ready work** that has been claimable for longer than the declared age is measured here
    for the reaper to surface. **Dead letters** each become a `bus.dead_letter` job parked in
    `awaiting_human`, a `bus_dead_lettered` gate, and a `QueueReaped` event -- in one
    transaction, idempotent by the dead letter's identity, so a second pass over the same dead
    letter changes nothing.
    """

    KNOWN_PHASES: Final = tuple(phase.value for phase in Phase)

    @classmethod
    @functools.cache
    def reap_event_drafts(cls) -> ReapEventDraftBuilder:
        return ReapEventDraftBuilder()

    DEFAULT_THRESHOLDS: Final = ReapThresholds()

    """The `[queue.reap]` defaults, for a store composed without a configuration."""
