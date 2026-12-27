# 0138 — A raw ledger row is removed only behind a proven copy, and every removal is recorded

**Status:** proposed — needs operator ratification; merging this record ratifies it · **Date:** 2026-12-27 ·
**Cites:** proposed sub-doctrine 7.g, sub-doctrines 7.a, 7.c, 8.g, 10.f, 12.c; ADR-0003, ADR-0055, ADR-0122 (proposed), ADR-0123 (proposed); the append-only non-negotiable ·
**Issue:** part of [#114](https://github.com/the-vibey-project/vibey/issues/114) ·
**Evidence:** `develop` at `9d5783ae8`, read 2026-12-27

**Bottom line:** once ratified, a row may leave the `event` table only when a segment that has
been read back and proven holds the same record, and an append-only audit record names the
removal in the same transaction. No code removes anything today, and none may until this
record is merged.

## Words used here

- **Raw row:** an event as a row of the PostgreSQL `event` table.
- **Segment:** a compressed, checksummed copy of a run of consecutive events, one row of the
  `ledger_segment` table (ADR-0122).
- **Retire:** to remove raw rows that a segment holds.

## Context

The `event` table only grows. ADR-0123 puts the question to the operator: may a raw row be
removed once an intact verified segment holds the same record? CLAUDE.md says "No updates,
no deletes", and ADR-0055 makes the database refuse both. On 2026-12-27 the operator was asked
that question and answered "Allow removal". That answer reached the lane that wrote this
record through its coordinator; the operator's merge of this record is what ratifies it.

## Decision

1. **The one exception.** Removing a raw row whose record a proven segment holds moves the
   record; it does not rewrite history. Nothing else is permitted: no `UPDATE`, no `TRUNCATE`,
   no dropped or detached partition, no removal of any segment, and no removal of a record
   that has no proven copy.
2. **Conditions, all of them, checked for the exact rows before any of them goes.** A check
   that fails or cannot be made leaves every row where it is, and says so (10.f).
   1. **Verified hash walk.** The walk of ADR-0122 decision 7 over the project's segments
      from `seq` 1 through the segment being retired reports no finding.
   2. **Segment readable.** The stored segment is read back from the database, not from
      memory, decompressed, and verified: stored digest, plaintext digest, record count and
      chain links.
   3. **Nothing lost.** The decoded records equal the raw rows, field for field, for every
      `seq` in the range, with no gap and no extra record.
   4. **Every reader reads segments.** Range reads, whole-ledger reads, narrow reads by kind,
      search, export and the no-loss gate's R6 give the same answer with the rows gone as
      with them present, proven by tests in the change that enables removal. A reader that
      still queries `event` alone blocks it (7.a).
3. **An audit record of each removal.** The removing transaction also inserts into a new
   append-only table, `ledger_retirement`, which is never itself retired: the project, the
   segment's range and digest, every removed `seq` with its event id and digest, the time, and
   the job and actor. No record, no removal: the two commit together or not at all. The
   ledger also gets one `ledger_rows_retired` event.
4. **The only way through the guard.** A migration lets the row trigger admit a `DELETE` only
   from a `SECURITY DEFINER` function, `ledger_retire_sealed`, owned by the owner role with a
   pinned `search_path`. It refuses unless a stored segment covers the whole range and a
   verification of that segment's digest is recorded. The application role gets `EXECUTE` on
   it and still no `DELETE`. `LedgerGuardInspector` learns this exact shape and fails on any
   other. `event_seq` is untouched, so a retired `seq` is never reused.
5. **Off unless declared.** Removal is a `[ledger]` key that defaults to off (12.c). Merging
   this record permits the mechanism; it turns nothing on.
6. **Order.** Removal code is written only after this record is merged, in a change of its
   own, after condition 2.4 holds.

## Alternatives rejected

- **Keep raw rows for ever.** Safe, and what runs today. It costs disk and never returns any.
- **Detach and drop `seq`-range partitions.** DDL is outside the guard (ADR-0123, F3), and
  `seq` is per project, so a range partition never goes cold (F5).

## Consequences

- ADR-0055 is amended by one admitted delete. Its grants are otherwise unchanged.
- After removal a segment is the only copy of its records in the database. Backups must carry
  `ledger_segment`, and the reader for every codec that wrote a segment must be kept.
- Reading an old record decompresses its segment.
- A delete frees space for reuse after vacuum; it does not by itself shrink the files.
- On ratification, the CLAUDE.md non-negotiable "The ledger is append-only" needs this
  exception written beside it, for example: "A raw row may be removed only as sub-doctrine
  7.g and ADR-0138 allow." That edit is the operator's and is not made here.

## Verification owed

- Everything above that describes the mechanism is design; none of it is built.
- A test on real PostgreSQL that the function's delete passes the guard and no other does.
- The disk actually reclaimed.
