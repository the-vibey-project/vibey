# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

import asyncpg

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.infrastructure.engine.repositories.interfaces.queue_reap_store_support_interface import (
    QueueReapStoreSupportInterface,
)
from vibey.infrastructure.engine.repositories.reap_event_draft_builder import ReapEventDraftBuilder

type _Connection = asyncpg.pool.PoolConnectionProxy | asyncpg.Connection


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

    _EXPIRED: Final = """
SELECT id, project_id, cycle, phase, kind, attempts, max_attempts, lease_expires_at
FROM job
WHERE state = 'leased' AND lease_expires_at < now() AND phase::text = ANY($1::text[])
ORDER BY lease_expires_at, id
"""

    _EXPIRED_ONE: Final = """
SELECT id, project_id, cycle, phase, kind, attempts, max_attempts, lease_expires_at
FROM job
WHERE id = $1 AND state = 'leased' AND lease_expires_at < now()
FOR UPDATE SKIP LOCKED
"""

    # A generation above 0 means the RabbitMQ backend dispatched the row (ADR-0044 §4):
    # only the message that names the next one can have it claimed again.
    _REQUEUE: Final = """
UPDATE job SET state = 'ready', lease_owner = NULL, lease_expires_at = NULL,
               run_after = greatest(run_after, now()), updated_at = now(),
               dispatch_seq = CASE WHEN dispatch_seq > 0 THEN dispatch_seq + 1 ELSE 0 END,
               dispatched_at = NULL
WHERE id = $1
RETURNING id, project_id, dispatch_seq, kind, run_after
"""

    _DISPATCH_OUTBOX: Final = """
INSERT INTO job_outbox (id, idempotency_key, payload)
VALUES (gen_random_uuid(), $1, $2::jsonb)
ON CONFLICT (idempotency_key) DO NOTHING
"""

    _PARK_LEASED: Final = """
UPDATE job SET state = 'awaiting_human', lease_owner = NULL, lease_expires_at = NULL,
               attempts = greatest(attempts - 1, 0), updated_at = now()
WHERE id = $1
"""

    _RAISE_GATE: Final = """
INSERT INTO human_gate (project_id, job_id, kind, prompt, options, default_answer, timeout_at)
VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7)
RETURNING gate_id
"""

    _READY: Final = """
SELECT j.project_id,
       count(*) AS ready,
       min(greatest(
           j.run_after,
           coalesce((SELECT max(p.updated_at) FROM job_dependency d
                     JOIN job p ON p.id = d.depends_on_job_id
                     WHERE d.job_id = j.id), j.run_after)
       )) AS since,
       now() AS observed_at
FROM job j
WHERE j.state = 'ready'
  AND j.run_after <= now()
  AND j.phase::text = ANY($1::text[])
  AND NOT EXISTS (
      SELECT 1 FROM job_dependency d
      JOIN job p ON p.id = d.depends_on_job_id
      WHERE d.job_id = j.id AND p.state <> 'succeeded'
  )
GROUP BY j.project_id
ORDER BY j.project_id
"""

    _PARKED_COUNT: Final = """
SELECT count(*) FROM job WHERE kind = $1 AND payload->>'queue' = $2
"""

    _PARKED_ANYWHERE: Final = """
SELECT id FROM job WHERE kind = $1 AND idempotency_key = $2 LIMIT 1
"""

    _LOCK_KEY: Final = "SELECT pg_advisory_xact_lock(hashtextextended($1, 0))"

    _LATEST_SIGHTING: Final = """
SELECT payload->>'action' FROM event
WHERE kind = 'QueueReaped' AND payload->>'action' IN ('surface', 'cleared')
  AND (coalesce(payload->>'source', 'broker'), payload->>'queue', payload->>'condition',
       payload->>'object', coalesce(payload->>'episode', ''))
    = ($1, $2, $3, $4, $5)
ORDER BY produced_at DESC, seq DESC LIMIT 1
"""

    _OPEN_SIGHTINGS: Final = """
SELECT project_id, payload FROM (
  SELECT DISTINCT ON (coalesce(payload->>'source', 'broker'), payload->>'queue',
                      payload->>'condition', payload->>'object',
                      coalesce(payload->>'episode', ''))
         project_id, payload
  FROM event
  WHERE kind = 'QueueReaped' AND payload->>'action' IN ('surface', 'cleared')
  ORDER BY coalesce(payload->>'source', 'broker'), payload->>'queue', payload->>'condition',
           payload->>'object', coalesce(payload->>'episode', ''), produced_at DESC, seq DESC
) latest
WHERE payload->>'action' = 'surface'
"""

    _PROJECT: Final = "SELECT cycle, phase FROM project WHERE id = $1"

    _PARK_DEAD_LETTER: Final = """
INSERT INTO job (project_id, cycle, phase, kind, state, idempotency_key, payload)
VALUES ($1, $2, $3, $4, 'awaiting_human', $5, $6::jsonb)
ON CONFLICT (project_id, idempotency_key) DO NOTHING
RETURNING id
"""

    @classmethod
    @functools.cache
    def reap_event_drafts(cls) -> ReapEventDraftBuilder:
        return ReapEventDraftBuilder()

    DEFAULT_THRESHOLDS: Final = ReapThresholds()

    """The `[queue.reap]` defaults, for a store composed without a configuration."""
