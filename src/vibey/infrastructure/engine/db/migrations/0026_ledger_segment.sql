-- Sealed ledger segments (vibey#114). One row is a verified copy of a contiguous run of one
-- project's events, seqs first_seq..last_seq inclusive. A segment is an additional copy:
-- nothing here removes a row from event. `codec` names the whole encoding of `data`, so a
-- reader knows how to open it; `digest` is the SHA-256 of `data` exactly as stored, so a
-- segment is verified without decompressing it.
CREATE TABLE ledger_segment (
    project_id  uuid        NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    first_seq   bigint      NOT NULL,
    last_seq    bigint      NOT NULL,
    codec       text        NOT NULL,
    digest      text        NOT NULL,
    data        bytea       NOT NULL,
    sealed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, first_seq),
    CONSTRAINT ledger_segment_range  CHECK (first_seq >= 1 AND last_seq >= first_seq),
    CONSTRAINT ledger_segment_codec  CHECK (codec <> ''),
    CONSTRAINT ledger_segment_digest CHECK (digest ~ '^[0-9a-f]{64}$')
);

CREATE INDEX ledger_segment_project_last ON ledger_segment (project_id, last_seq);

-- Append-only, as the ledger is (ADR-0055): a sealed segment is never rewritten or removed,
-- and a stray write is refused loudly. No GRANT: the writer's change adds SELECT and INSERT.
CREATE TRIGGER ledger_segment_append_only
    BEFORE UPDATE OR DELETE ON ledger_segment
    FOR EACH ROW EXECUTE FUNCTION public.ledger_refuse_rewrite();

CREATE TRIGGER ledger_segment_no_truncate
    BEFORE TRUNCATE ON ledger_segment
    FOR EACH STATEMENT EXECUTE FUNCTION public.ledger_refuse_rewrite();
