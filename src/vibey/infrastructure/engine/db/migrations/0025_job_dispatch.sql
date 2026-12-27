-- Dispatch lifecycle (ADR-0044 §4): a job carries the generation of its latest dispatch, and
-- the dispatches not yet handed to a broker wait in job_outbox, written in the same
-- transaction as the job. The PostgreSQL queue backend ignores both.
ALTER TABLE job ADD COLUMN dispatch_seq bigint NOT NULL DEFAULT 0;
ALTER TABLE job ADD COLUMN dispatched_at timestamptz;

CREATE INDEX job_ready_dispatch ON job (dispatched_at) WHERE state = 'ready';

CREATE TABLE job_outbox (
    id               uuid        PRIMARY KEY,
    idempotency_key  text        NOT NULL UNIQUE,
    payload          jsonb       NOT NULL,
    status           text        NOT NULL DEFAULT 'pending',
    attempt_count    integer     NOT NULL DEFAULT 0,
    last_error       text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    sent_at          timestamptz,
    claimed_at       timestamptz,
    CONSTRAINT job_outbox_status CHECK (status IN ('pending','sending','sent','failed'))
);

CREATE INDEX job_outbox_pending ON job_outbox (created_at) WHERE status = 'pending';
