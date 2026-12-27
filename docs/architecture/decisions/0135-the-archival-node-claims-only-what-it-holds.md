# 0135 — The archival node: what it stores, serves and costs

**Status:** proposed — needs operator ratification; merging this record ratifies it · **Date:** 2026-12-27 ·
**Cites:** sub-doctrines 7.a, 7.c, 8.g, 10, 10.a, 10.f, 12.c, proposed 10.p; ADR-0003, ADR-0040, ADR-0055, ADR-0122 (proposed), ADR-0123 (proposed); the append-only non-negotiable ·
**Issue:** [#1520](https://github.com/the-vibey-project/vibey/issues/1520), part of [#114](https://github.com/the-vibey-project/vibey/issues/114) ·
**Evidence:** `develop` at `c444eea17`, read 2026-12-27. Each behaviour below is marked **existing** or **proposed**.

**Bottom line:** there is no archival node yet. The setting that names one exists and nothing
reads it. This record says what the node will store and serve, and what is known about its
cost, which is its shape and no figure.

## Words used here

- **Ledger:** the append-only record of what happened in a project. Each record is an **event**
  with a **`seq`**, its position in that project, counting from 1 (ADR-0003).
- **Raw record:** an event as a row of the PostgreSQL `event` table, readable as it is.
- **Segment:** a compressed, checksummed copy of a run of consecutive events, one row of the
  `ledger_segment` table.
- **Tier:** where a record sits by age: raw (newest), compressed, then archive.
- **Seal:** to write a segment. **Retire:** to remove a raw row that a verified segment holds.
- **Archival node:** a deployment (one vibey installation and its database) that has opted in to
  keeping the whole ledger and to answering for it.

## Context: what the tree does today (existing)

- `TierConfig` has `standard_n`, `mid_tier_n`, `archive_tier` (default on) and `archival_node`
  (default off). `archival_node` without `archive_tier` is refused
  (`src/vibey/domain/engine/models/tier_config.py`). No `vibey.toml` key loads it, and no code
  acts on `archival_node`.
- `ledger_segment` exists and is append-only by trigger
  (`src/vibey/infrastructure/engine/db/migrations/0026_ledger_segment.sql`).
  `LedgerSegmentCodec` seals and opens `jsonl+zlib` segments, and `PostgresLedgerSegmentStore`
  stores them. Nothing in the running system constructs the store, so nothing is sealed.
- `PostgresLedgerRepository.range()` and `all_for_project()` merge raw rows and segments when
  they are given a segment store. The composition root gives them none
  (`src/vibey/bootstrap/engine/services/postgres_resources_factory.py`). `vibey ledger search`
  reads no segments.
- `TierManager` compresses and removes raw records over an in-memory store only. Nothing
  constructs it.
- The database refuses `UPDATE`, `DELETE` and `TRUNCATE` on `event` and on `ledger_segment`
  (ADR-0055). So **every deployment keeps every record today**: no node has compacted anything
  away, and there is nothing yet that only an archival node would hold.
- No job rotates records, no node talks to another, and `vibey ledger` has no `tiers`,
  `archive`, `restore` or `verify` command.

## Options considered

1. **Wait for the node to be built, then document it.** Nothing wrong can be written, but the
   builder has no statement to build against, and the word keeps being used undefined
   (`docs/plans/data-model.md` already says an archival node checks a published shard).
2. **Document it as if it runs.** Refused: 10.f, and ADR-0040's rule that unknown stays unknown.
3. **Propose the contract now and mark every line** (chosen). It decides what the role promises
   and leaves transport, location and sharding to the operator.

## Decision

### What it stores

| Behaviour | Status |
|---|---|
| The raw tier: at least the newest record of each project (`standard_n >= 1`) | **existing** as a `TierConfig` rule; no rotation applies it |
| Every record from `seq` 1 to the newest, for every project it claims, as raw rows, segments or both | **proposed**. It holds today only because every deployment keeps every row |
| Every segment it has sealed or received, never removed | **proposed** for received ones; **existing** that the database refuses to remove a segment |
| If ADR-0123's retiring is ever allowed, it may move a record from a raw row into a verified segment, never out of the node | **proposed** |
| The events in full, including those the publication policy would withhold | **proposed** |

A node that is not archival keeps its raw and compressed windows and the segments it sealed
(#114). Dropping anything more needs the delete that ADR-0123 leaves to the operator, and this
record does not decide it.

### What it serves

| Behaviour | Status |
|---|---|
| Its own reads, one ordered answer across raw rows and segments | **existing** in the repository class; **not wired** |
| Search across every tier (7.a) | **proposed**; search reads raw rows only |
| The check of a published shard: recompute the chain head and compare it with the shard's `chain.head` | **existing** as a property of any holder of the full ledger (`application/engine/services/ledger_publication.py`); no command does the comparison for you |
| History to another node that no longer has it: whole segments, with their digests, to an authenticated peer | **proposed**; no transport exists |
| Anyone else: only what the publication policy lets out (7.a, 7.c), never the full records | **proposed** for the node; **existing** for `vibey ledger export` |

It serves what it holds and says which span that is. A range it cannot produce or verify is
answered as missing, with the reason, never as a shorter list (**proposed** for the node;
**existing** that a segment which does not open raises instead of leaving a gap).

It does not run jobs for other nodes, decide their gates or write their ledgers.

### What it costs

**No cost has been measured, so this record gives no figure** (8.g, 10.f). What is known is the
shape:

| Cost | What drives it | Status |
|---|---|---|
| Disk | Grows with every record, without end (10: storage is never assumed infinite) | **existing** |
| Extra disk for segments | A segment is a second copy. Until retiring is allowed, sealing costs disk and saves none (ADR-0123) | **proposed** (nothing is sealed today) |
| Ratio, write amplification, restore time | The codec and window size of ADR-0122 | **unmeasured**; [#1521](https://github.com/the-vibey-project/vibey/issues/1521) |
| Processor time | Sealing, and deep verification, which decompresses | **unmeasured** |
| Network | Serving peers | **proposed**; depends on a transport |
| Care | Its copy is only as safe as its backups, and it holds unpublished records that must be protected as the database is | **proposed** |

A figure is added here or in the docs only from a tracked run.

### Opting in

- Off by default: `archival_node` is `False` (**existing**).
- A `[ledger] archival_node` key in `vibey.toml` turns it on (**proposed**, 12.c).
- A node that opts in late claims the span it can verify, not the span it wishes it had
  (**proposed**).
- A node that cannot hold the work fails loudly (10); it never makes room by dropping history
  (**proposed** for the node).

## The rule (proposed sub-doctrine 10.p)

An archive claims only what it holds. It is the conduct in this record that must survive a
rewrite; the tiers, tables and codec are mechanism. The text is in
`docs/governance/doctrines.md`.

## Consequences

- The builder of the node has a contract: completeness, a stated span, loud gaps, no public
  access to full records.
- Nothing changes at run time with this record.
- A node holding the only full copy is one machine. Surviving erasure (10.a) needs more than
  one, which the peer exchange must provide.

## Not decided here (operator's, from #114)

- Whether multi-node sharding is in scope.
- Where the archive lives by default: the blob surface (Garage), the forge, or both.
- What "stored encrypted on github / forgejo" means against 7.a.
- Whether a raw row may be removed once a verified segment holds it (ADR-0123).

## Verification owed

Every **proposed** row: the wiring, the search across tiers
([#1518](https://github.com/the-vibey-project/vibey/issues/1518)), the chaos test
([#1519](https://github.com/the-vibey-project/vibey/issues/1519)), the peer exchange, which has
no issue yet, and the measurements (#1521).
