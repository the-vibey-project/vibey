-- The forge-state ledger (vibey#136, vibey#1573; ADR-0112). One forge_record row is one
-- sealed record of a forge artifact. `record` is the canonical line the seal was computed
-- over, kept as text so it verifies byte for byte; jsonb would rewrite numbers. The other
-- columns copy what it says. `position` orders one chain, and its uniqueness means two
-- writers cannot both extend the same head. A forge record belongs to a repository, not to a
-- project, so it is not an event.
CREATE TABLE forge_record (
    sha256          text        PRIMARY KEY,
    forge           text        NOT NULL,
    repository      text        NOT NULL,
    forge_class     text        NOT NULL,
    position        bigint      NOT NULL,
    native_class    text        NOT NULL,
    native_id       text        NOT NULL,
    captured_at     timestamptz NOT NULL,
    payload_sha256  text        NOT NULL,
    prev            text,
    record          text        NOT NULL,
    CONSTRAINT forge_record_chain    UNIQUE (forge, repository, forge_class, position),
    CONSTRAINT forge_record_position CHECK (position >= 1),
    CONSTRAINT forge_record_head     CHECK ((position = 1) = (prev IS NULL)),
    CONSTRAINT forge_record_digests  CHECK (
        sha256 ~ '^[0-9a-f]{64}$' AND payload_sha256 ~ '^[0-9a-f]{64}$')
);

CREATE INDEX forge_record_object
    ON forge_record (forge, repository, forge_class, native_id, captured_at);

-- Each completed capture's manifest, as written.
CREATE TABLE forge_capture (
    forge       text        NOT NULL,
    repository  text        NOT NULL,
    position    bigint      NOT NULL,
    captured_at timestamptz NOT NULL,
    manifest    text        NOT NULL,
    PRIMARY KEY (forge, repository, position),
    CONSTRAINT forge_capture_position CHECK (position >= 1)
);

-- Append-only, as the ledger is (ADR-0055): refused loudly, never silently ignored.
CREATE TRIGGER forge_record_append_only
    BEFORE UPDATE OR DELETE ON forge_record
    FOR EACH ROW EXECUTE FUNCTION public.ledger_refuse_rewrite();

CREATE TRIGGER forge_record_no_truncate
    BEFORE TRUNCATE ON forge_record
    FOR EACH STATEMENT EXECUTE FUNCTION public.ledger_refuse_rewrite();

CREATE TRIGGER forge_capture_append_only
    BEFORE UPDATE OR DELETE ON forge_capture
    FOR EACH ROW EXECUTE FUNCTION public.ledger_refuse_rewrite();

CREATE TRIGGER forge_capture_no_truncate
    BEFORE TRUNCATE ON forge_capture
    FOR EACH STATEMENT EXECUTE FUNCTION public.ledger_refuse_rewrite();
