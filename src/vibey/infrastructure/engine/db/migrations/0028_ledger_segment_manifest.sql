-- The manifest of a sealed segment (vibey#114; ADR-0122 decisions 5 and 7, proposed): what
-- the hash walk reads instead of decompressing `data`. A segment written without one stays
-- readable and fails the walk; all six columns are set together or not at all. Additive:
-- no existing row is touched, and the append-only triggers of 0026 are unchanged.
ALTER TABLE ledger_segment
    ADD COLUMN plaintext_digest text,
    ADD COLUMN plaintext_bytes  bigint,
    ADD COLUMN prev_link        text,
    ADD COLUMN end_link         text,
    ADD COLUMN chain_scheme     text,
    ADD COLUMN event_digests    jsonb;

ALTER TABLE ledger_segment
    ADD CONSTRAINT ledger_segment_manifest CHECK (
        num_nulls(plaintext_digest, plaintext_bytes, prev_link,
                  end_link, chain_scheme, event_digests) IN (0, 6)
    );
