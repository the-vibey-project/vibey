# 0123 — Rotating the ledger through its storage tiers without breaking append-only

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 7.a (`docs/governance/doctrines.md:74`), 7.c (`:84`), 8.c (`:270`), 8.g (`:402`), 9.b (`:506`), 10.a (`:560`), 10.f (`:594`), 12.c (`:656`); ADR-0003, ADR-0004, ADR-0009, ADR-0044, ADR-0055; the append-only, no-blocked-worker and idempotent-replay non-negotiables ·
**Issue:** [#773](https://github.com/the-vibey-project/vibey/issues/773), from #114 · **Related:** ADR-0122 (segment format, proposed in #772)

## Context

#114 asks for records to move from raw to compressed to archive and to leave the hot table once a verified copy exists. The ledger refuses every delete. Read at this commit:

- `event` is `PARTITION BY RANGE (seq)` (`src/vibey/infrastructure/engine/db/migrations/0013_ledger_partitioning.sql:35`) with one DEFAULT partition (`:41`), keyed by `(project_id, seq)` (`:33`).
- `seq` is per project: `event_seq` holds one counter per project (`migrations/0002_event.sql:30`), and `append_event` claims from it (`0013_ledger_partitioning.sql:100-103`).
- 0013's `DO INSTEAD NOTHING` rules (`:65-66`) no longer exist at head. Migration 0016 dropped them for a `BEFORE UPDATE OR DELETE` row trigger and a `TRUNCATE` trigger that raise (`0016_ledger_append_only_guard.sql:28-37`), and 0017 pinned their functions' `search_path`.
- The application role holds `SELECT` and `INSERT` on `event` and nothing else (ADR-0055; `src/vibey/infrastructure/engine/repositories/ledger_guard.py:35-40`). Only the owner, used for migrations, could ever rewrite.
- `TierManager` already removes the raw copy after compressing it (`src/vibey/infrastructure/engine/services/tier_manager.py:65`), but only over the in-memory store (`repositories/in_memory_ledger_tier_store.py:21`), and nothing constructs it.
- A chunk is identified by two chain links (`src/vibey/domain/engine/services/ledger_chain.py:20`). R6 of the no-loss gate folds `seq` and digest over the whole range (`src/vibey/domain/engine/services/noloss.py:156`; `ledger.py:104-111`).
- `LedgerSegment` carries the range, codec and digest (`ledger_segment.py:11-20`), and `LedgerSegmentConflict` exists for a clashing seal (`models/ledger_segment_conflict.py`). No `ledger_segment` table exists.
- A job's idempotency key hashes project, cycle, kind and subject (`src/vibey/domain/engine/services/job.py:103-105`). `EnqueueRequest` needs a `phase` and has no priority (`application/engine/contracts/enqueue_request.py:18`, `:23-24`). Leases by kind are in `bootstrap/engine/services/bootstrap_support.py:573-588`.

Facts about PostgreSQL, run on PostgreSQL 18.4 on macOS in a scratch schema that was dropped afterwards:

- **F1.** A bounded partition cannot be added while the DEFAULT partition holds a row in its range: `updated partition constraint for default partition "t_default" would be violated by some row`.
- **F2.** `DETACH PARTITION ... CONCURRENTLY` is refused: `cannot detach partitions concurrently when a default partition exists`.
- **F3.** With a row trigger refusing `UPDATE` and `DELETE` on the parent, `DETACH PARTITION` then `DROP TABLE` still removed a row. DDL is outside the guard.
- **F4.** A `BEFORE DELETE ... FOR EACH ROW` trigger on a partitioned parent refused a `DELETE` out loud.
- **F5.** Because `seq` starts at 1 in every project, a seq-range partition never goes cold: the first window keeps receiving the first events of every new project. This follows from `0002_event.sql:30`.

## Options considered

| | A. Raw forever; tiers are copies | B. Detach and drop seq ranges | C. Re-key: LIST by project, then RANGE by seq | D. Guarded delete behind a sealed segment |
|---|---|---|---|---|
| Append-only | Untouched | Removes rows where no rule sees it (F3) | Same as B, per project | A stated exception: a delete admitted only when a verified copy covers the row |
| Replay | A seal replays as a no-op | DDL replay needs care | DDL at project creation and ahead of every seq | A retired range replays as a no-op |
| No blocked worker | Yes | Plain detach takes a lock on `event` (F2) | Same | Yes |
| R6 and gapless seq | Holds | Holds only if reads merge segments | Same | Same |
| ORM standard | No new raw SQL outside migrations | Partition DDL at runtime | Partition DDL at runtime | One function call |
| 7.a, 7.c, 10 | Full history stays searchable | Search must read segments | Same | Same |
| #114 disk goal | Not met | Not met (F5) | Met | Met as space reused after vacuum |

C also needs a 0013-style copy of the whole ledger. No fifth option (a periodic table swap) was found that does not rewrite history wholesale.

## Decision

**Stage one is A and may be built now. Stage two is D and waits for the operator's ruling.**

1. **Job.** Kind `ledger.rotate`, on the job queue of ADR-0044, not a model loop's queue (8.c): it is not model work. One job seals one window of ADR-0122's `W` records. `idempotency_key(project_id, 0, "ledger.rotate", "<first_seq>-<last_seq>")`; the cycle is fixed at 0 so a new cycle does not re-enqueue a sealed window. `phase` is the project's current phase, payload `{first_seq, last_seq, codec}`, `max_attempts` 7, lease 15 minutes in `_KIND_LEASES`. The worker's maintenance sweep enqueues every whole window that lies wholly outside the raw tier. Nothing waits on a person.
2. **One run.** (i) Read the window's raw rows; fewer than `W` contiguous rows is a failure, never a short seal. (ii) Seal them with the manifest of ADR-0122. (iii) Put the segment: the same seal is a no-op, a different seal of an overlapping range raises `LedgerSegmentConflict`. (iv) Read it back and deep verify: digest, record count, chain links, plaintext digest. (v) Append `ledger_segment_sealed` with bytes in, bytes out, ratio, duration and records (8.g), once per segment digest. (vi) Stage two only: retire.
3. **Retire (stage two).** A migration lets the row trigger admit a `DELETE` only for a row covered by a segment recorded as verified, and only from a `SECURITY DEFINER` function, `ledger_retire_sealed(project_id, first_seq, last_seq)`, owned by the owner role with a pinned `search_path`. The application role gets `EXECUTE` on it and still no `DELETE`. `UPDATE` and `TRUNCATE` stay refused for everyone. The job appends `ledger_rows_retired`. `event_seq` is untouched, so a retired seq is never reused.
4. **Partitions ahead of seq:** none. The DEFAULT partition stays (F1, F5).
5. **Existing classes.** `TierManager` is re-implemented over an async segment store port; its per-record port and `InMemoryLedgerTierStore` are retired for an in-memory segment store fake. Reads merge raw rows and segments, raw first.
6. **Ledger and measurement.** The two new `EventKind` members are classified in the publication policy in the same change.

## How each non-negotiable still holds

**Never block a worker on a human.** The job is mechanical. The one human decision, whether stage two exists, is a ruling about what is built, not a gate a job waits on.

**The ledger is append-only.** In stage one nothing is removed. Stage two would remove a row only after a verified copy of the same bytes exists, which moves a record and does not rewrite it. Whether that meets "no deletes" is the operator's to rule, and is not assumed here.

**Every job is idempotent under replay.** The key names the window, the seal is deterministic, a repeated put is a no-op, and retiring an already retired range deletes nothing.

**The no-loss gate.** `seq` stays gapless across raw and segments together; R6 is computed over the merged view as ADR-0122 says. A gap is a failure.

**`domain/` stays pure.** Window selection and verification are domain services; the queue, the store and the function call are infrastructure.

**Everything configurable** (12.c). `standard_n`, `mid_tier_n`, `W`, the codec and whether to retire are `[ledger]` keys. Retiring defaults to off.

**Credits are not a rate limit; capacity outranks completion.** Rotation calls no engine and touches neither.

## Consequences

- Stage one costs disk rather than saving it: it keeps the raw rows and adds segments.
- Stage two adds the only admitted delete in the schema, so `LedgerGuardInspector` must learn its exact shape and fail on any other.
- A delete frees space for reuse after vacuum; it does not by itself shrink the files.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Files |
|---|---|---|---|
| segment-store-port | Async segment store port and fake | Replaces the per-record port | interface, fake, test |
| segment-table | `ledger_segment` migration and ORM | Next free migration, `0025` or later | migration, repository, test |
| window-plan | Which windows are due | Pure domain service | service, interface, test |
| rotate-handler | The `ledger.rotate` handler and events | Steps i to v | handler, interface, test |
| rotate-config | `[ledger]` keys | Defaults wait on open question 3 | config, test |
| rotate-wiring | Sweep, lease and handler table | Composition root | `bootstrap_support.py`, test |
| tiered-reads | Reads and search over raw plus segments | Raw wins | repository, test |
| tier-manager | Re-implement or retire `TierManager` | Over the segment port | service, test |
| guarded-retire | The function, trigger change and inspector | Only after the ruling | migration, inspector, integration test |

## Open decisions for the operator

**Not answered here:** is removing a raw row from `event`, once an intact verified segment holds the same record, permitted under "The ledger is append-only. No updates, no deletes"?

From #114, word for word and also not answered:

2. > **"Sharding"**: is declarative partitioning inside one PostgreSQL enough, or is
   > multi-node sharding (several database servers) in scope?
3. > **Defaults for N and M.** Set by measurement (8.g) on this repository's ledgers, or
   > fixed by you?
4. > **Where does the archive live by default:** the blob surface (Garage, 8.b), the forge
   > (per the comment), or both?

## Verification owed

- A chaos-style test on real PostgreSQL: rotation under concurrent appends, with workers killed between steps (#114's acceptance).
- F1 to F4 on PostgreSQL 14 to 17 and on Arch Linux; they were run only on 18.4 on macOS.
- That a `SECURITY DEFINER` delete passes the guard and no other statement does.
- The disk actually reclaimed by stage two.
