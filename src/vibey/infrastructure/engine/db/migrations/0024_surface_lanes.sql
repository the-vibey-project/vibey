-- Surface lanes (sub-doctrine 8.f): the intent record of guarded operations and the parked dead
-- letters. Operational state, like job and job_outbox -- not the ledger. A surface operation
-- belongs to no project, so a parked one cannot be a human_gate row.
CREATE TABLE surface_operation (
    surface         text        NOT NULL,
    op_id           text        NOT NULL,
    operation       text        NOT NULL,
    request_digest  text        NOT NULL,
    state           text        NOT NULL,
    result          jsonb,
    detail          text        NOT NULL DEFAULT '',
    request_id      text        NOT NULL,
    instance        text        NOT NULL,
    attempts        integer     NOT NULL DEFAULT 1,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (surface, op_id),
    CONSTRAINT surface_operation_state CHECK (state IN ('started','done','failed','parked')),
    CONSTRAINT surface_operation_attempts CHECK (attempts >= 1),
    CONSTRAINT surface_operation_detail_bounded CHECK (char_length(detail) <= 2000)
);

CREATE TABLE surface_dead_letter (
    id                  uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    surface             text        NOT NULL,
    operation           text        NOT NULL,
    op_id               text        NOT NULL,
    request_id          text        NOT NULL,
    dedupe_key          text        NOT NULL,
    reason              text        NOT NULL,
    detail              text        NOT NULL DEFAULT '',
    attempts            integer     NOT NULL DEFAULT 0,
    delivery_count      integer     NOT NULL DEFAULT 0,
    instance            text        NOT NULL,
    dead_lettered_at    timestamptz NOT NULL,
    recorded_at         timestamptz NOT NULL DEFAULT now(),
    request             jsonb       NOT NULL,
    retained            boolean     NOT NULL,
    answered_at         timestamptz,
    answered_by         text,
    requeue_request_id  text,
    CONSTRAINT surface_dead_letter_dedupe UNIQUE (surface, dedupe_key),
    CONSTRAINT surface_dead_letter_reason CHECK (reason IN (
        'malformed','wrong_surface','delivery_limit','retries_exhausted','failed','expired',
        'outcome_unknown','key_reused'
    )),
    CONSTRAINT surface_dead_letter_detail_bounded CHECK (char_length(detail) <= 2000),
    CONSTRAINT surface_dead_letter_counts CHECK (attempts >= 0 AND delivery_count >= 0),
    CONSTRAINT surface_dead_letter_answer CHECK ((answered_at IS NULL) = (answered_by IS NULL))
);

CREATE INDEX surface_dead_letter_open ON surface_dead_letter (surface, dead_lettered_at DESC)
    WHERE answered_at IS NULL;
