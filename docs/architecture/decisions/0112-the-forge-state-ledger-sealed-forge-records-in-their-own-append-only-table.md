# 0112 — The forge-state ledger: sealed forge records in their own append-only table, written once per seal

**Status:** proposed · **Date:** 2026-12-19 · **Cites:** sub-doctrines 7.a (`src/vibey_tools/gh/docs/doctrines.md:74`), 7.c (`:84`), 8.b (`:165`), 9.b (`:506`), 10.e (`:584`), 10.f (`:586`), 12.c (`:648`), SD-01 sections 1 and 7 (`src/vibey_tools/gh/docs/sd-01-counterparties-trust-verification.md`) · **Related:** ADR-0002, ADR-0003, ADR-0016, ADR-0017, ADR-0111, #114, #136 · **Evidence:** the design spike for #136 slice S4 (issue #806), read at `develop` 6e4af1865 on 2026-12-19

**Owes:** nothing as conduct; this record decides where a mechanism lives (ADR-0020). The question of what part of a forge record may be published is the operator's and is quoted, unanswered, under "Open decisions for the operator".

## Context

`vibey-gh forge-snapshot` (#136, first slice) reads a forge's own state into plain files the project owns. It is deliberately file-only: it "writes nothing into the vibey ledger: that writer needs the storage tiers of vibey#114 and is a later slice" (`src/vibey_tools/gh/vibey_gh/forge_snapshot.py:17-18`). What exists and what is missing:

- **A sealed record and a store seam.** Each record is an envelope with `forge`, `repository`, `class`, `native_class`, `native_id`, `captured_at`, `payload`, `payload_sha256`, `prev` and `sha256` (`forge_snapshot.py:92-101`). `sha256` seals every other field including `prev`, and `payload_sha256` is the content's identity (`src/vibey_tools/gh/docs/forge-snapshot.md:196-200`). The store is already an interface, `SnapshotStoreInterface` with `manifest`, `chain`, `append` and `write_manifest` (`vibey_gh/interfaces/forge_snapshot_interface.py:217-251`); its own module says "the vibey ledger writer is a second store" (`:11-12`). The file implementation is `JsonlSnapshotStore` (`forge_snapshot.py:445`); its `append` (`:475`) writes a record only when the payload differs from the latest for that native object, which is the idempotence a second store must keep.
- **A point-in-time rule.** The state at a moment is the latest record per native object whose `captured_at` is at or before it (`forge-snapshot.md:201-203`).
- **A canonical form shared with the ledger.** The bytes on disk are the canonical form, and the same form `vibey.domain.ledger` uses (`src/vibey/domain/ledger.py:310-314`; `src/vibey_tools/gh/test/test_forge_snapshot.py:392-394`).
- **The `event` table is per project.** It has `project_id uuid NOT NULL REFERENCES project(id)`, a per-project `seq` and `correlation_id uuid NOT NULL` (`src/vibey/infrastructure/db/migrations/0013_ledger_partitioning.sql:18-35`), one DEFAULT partition (`:40-41`), and rules that make an update or delete do nothing (`:65-66`). A forge record belongs to a repository, not to a delivery project.
- **Redaction happens before the digest, and leaves no record of itself.** `append` runs `redact_payload` and recomputes the digest over what lands in the column (`src/vibey/infrastructure/db/ledger_repository.py:103-110`; `src/vibey/infrastructure/ledger/redact.py:280`), the marker is `[REDACTED]` (`redact.py:25`). A forge record is sealed over its payload in vibey-gh, so rewriting the payload after sealing breaks the seal.
- **Tiers are per project.** `reconcile_tiers(project_id, config)` (`src/vibey/infrastructure/ledger/tier_manager.py:48`).
- **The published shard.** `LedgerShardStore` keeps the file a repository commits for sub-doctrine 7.a (`src/vibey/application/interfaces/ledger.py:159-165`); `vibey ledger export` and `site` produce it (`src/vibey/cli/ledger_publication.py:200,225`).
- **Ports and fakes.** The registered-fake table is `tests/fakes/test_port_parity.py:25-30`; tables are registered for the ORM in `ORM_TABLE_MODELS` (`src/vibey/infrastructure/db/orm_models.py:694`).
- **Migrations.** The latest is `0023_acp_session.sql`; the issue's "0016" was taken long ago, so the next free number is 0024 at this commit and must be re-read when the migration is written.

## Options considered

**A. A separate `forge_record` table.** Rows are the sealed records unchanged; the record's `sha256` is the primary key, so writing the same record twice is a no-op; rows are scoped by `(forge, repository, class)`; `prev` keeps each class's chain. No `project_id`, `phase` or `seq` is invented. Cost: a second relation to search, tier and publish.

**B. Forge `EventKind`s in `event`.** One ledger for search and range digests. But every row needs a `project_id`, `phase` and `correlation_id` that a repository does not have; forge volume interleaves with a project's gapless `seq`; the ledger's redaction rewrites the payload and breaks the seal (`ledger_repository.py:103-110`); and `EventKind` is a closed vocabulary (`ledger.py:37`) so a forge class would be a ledger-wide change. `event_digest` is not unique, so idempotence would need a second mechanism.

**C. Files only, indexed by the ledger.** Keeps vibey-gh's store as the only writer and adds an index row per capture. It avoids a migration, but a database is then not the source of truth for a record the project says it owns, the index can disagree with the files, and the point-in-time read depends on a directory being present.

## Decision

**Option A.** Nothing I read contradicts it. The seal is the deciding fact: a forge record is sealed before it reaches vibey, the ledger's own redaction would break that seal, and `event` has no honest value for a repository's `project_id`. A separate relation lets the record go in unchanged and lets the primary key do the idempotence. Option B's single-ledger search is real, and is recovered by a read-side view or a search command over both relations, not by forcing one table to hold two shapes.

## The migration

A forward-only, checksummed migration, `NNNN_forge_record.sql`, where `NNNN` is the next free number when the lane is cut (0024 at this commit):

- `forge_record`: every envelope field, `payload jsonb`, `sha256 text PRIMARY KEY`, `prev text`, and an index on `(forge, repository, class, native_id, captured_at)` for point-in-time reads.
- `forge_capture`: each capture's manifest, append-only too.
- The same `DO INSTEAD NOTHING` rules as `event` (`0013:65-66`).
- Range partitioning with one DEFAULT partition as `0013:40-41` does, so #114's rotation can adopt the table without moving rows by hand.

I have not applied it to PostgreSQL; that is owed (below).

## The idempotent writer

An application port, `ForgeRecordSink`, in `src/vibey/application/interfaces/forge_records.py`, with an in-memory fake registered in the port table (`tests/fakes/test_port_parity.py:25-30`). The PostgreSQL implementation lives in `src/vibey/infrastructure/db/`, goes through the ORM seam (`PostgresOrmInterface.transaction()` with `pg_insert(...).on_conflict_do_nothing(index_elements=[sha256])`), never raw SQL, and registers its models in `ORM_TABLE_MODELS` (`orm_models.py:694`), so the append-only guard covers them (ADR-0016). **The property:** the same record digest is written once, so a replayed capture writes nothing new (every job is idempotent under replay).

## The vibey-gh sink

vibey-gh keeps `dependencies = []` and gains nothing. The ledger store is a second implementation of its existing `SnapshotStoreInterface`, living in `src/vibey/infrastructure/` (vibey may import the dependency-free vibey-gh, as `domain/sabbath.py` already does), and it delegates to the port. The file store stays; one capture can write both. This is dogfooding the seam the family already ships (10.e), not a parallel path.

## Redaction (7.c)

Redaction happens **before sealing**, inside the capture, so a record's seal verifies identically in the file and in the ledger. vibey-gh declares per-class `redact` paths and, when vibey runs the capture into the ledger, vibey injects its own redactor (`redact.py:280`) through a new stdlib-only redactor interface in vibey-gh, so free-text credentials are caught too and not only declared paths. Every redaction stays visible as `[REDACTED]` (`redact.py:25`), and the manifest counts redactions per class, so none is silent (7.c). People's private details follow SD-01 section 1. Two things this ADR does **not** claim: that every credential shape is caught (the redactor is shape-based), and that a redaction can be undone (it cannot; the original is not kept).

## Tier placement (#114)

`forge_record` is its own tiered relation and not part of `event`'s per-project tiers (`tier_manager.py:48` is keyed by project). The first slice lands on the DEFAULT partition and does not wait for #114; #114's rotation extends to `forge_record` by range on `captured_at`. I did not read #114's child list for this record, so **I do not name the child that owns this**; the need is for #114's owner to assign.

## Consequences

- **Easier:** a record written once is verifiable forever (seal and chain), replay-safe, and a point-in-time read is one indexed query.
- **Harder:** a second relation to search, back up and tier; search across forge state and project events is a view or command that spans two relations, not one table.
- **Stays unanswered:** what is published (below), how a second forge's records share the table (the key includes `forge`, so it should, and the Forgejo reader is the test), and how this connects to the relay design of ADR-0111 (a mirror needs the head identity a record carries).

## Lanes this unblocks

| Slug-to-be | Title | Scope | Size |
|---|---|---|---|
| `roadmap-136-ledger-forge-migration` | The `forge_record` and `forge_capture` migration | one `.sql` file and its applying test | S |
| `roadmap-136-ledger-forge-models` | ORM models for both tables, registered in `ORM_TABLE_MODELS` | one models file and its test | S |
| `roadmap-136-ledger-forge-port` | `ForgeRecordSink` port and in-memory fake, registered | one interface, one fake, parity row | S |
| `roadmap-136-ledger-forge-writer` | The PostgreSQL writer with `on_conflict_do_nothing` | one source file, its interface, one test | M |
| `roadmap-136-ledger-forge-store` | A `SnapshotStoreInterface` implementation over the port, in `src/vibey/infrastructure/` | one source file, its interface, one test | M |
| `roadmap-136-gh-redactor-seam` | vibey-gh's stdlib-only redactor interface and per-class `redact` paths | one source file, its interface, one test | M |
| `roadmap-136-ledger-forge-capture-cli` | A capture command that writes the file store and the ledger store | one CLI file and its test | M |
| `roadmap-136-ledger-forge-state-as-of` | `vibey ledger forge-state --as-of MOMENT`: the latest record per native object with `captured_at` at or before the moment (`forge-snapshot.md:201-203`) | one source file, its interface, one test | M |

## Open decisions for the operator

Quoted from #136's open question 3, and **not answered here**:

> **Public or private?** Captured comments include people's text. The public ledger shard (7.a) needs a policy for what is published versus kept in a private tier.

Until it is answered, the design does exactly this: forge records are held in the database and are **not** added to the published shard (`LedgerShardStore`, `application/interfaces/ledger.py:159-165`), because SD-01 section 7 says silence from the operator means no.

## Verification owed

- That a record's seal verifies after a round trip through the ledger, byte for byte.
- That a replayed capture writes nothing new.
- That the migration applies on PostgreSQL 17 (integration tier); I have not run it.
- That the canonical-form test (`test_forge_snapshot.py:392-394`) stays green.
- That the redactor seam catches a credential in free text, and that the manifest's per-class count matches the number of `[REDACTED]` markers.
