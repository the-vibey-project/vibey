# 0144 — Refreshing a project's settings, and planning BUILD again

**Status:** proposed — needs operator ratification · **Date:** 2026-12-30 ·
**Cites:** sub-doctrines 10.f, 12.c · **Related:** ADR-0018, ADR-0092, ADR-0143

## Context

`vibey new` copies `vibey.toml`'s runtime tables into the project record. Nothing read them
again, so a project made before a setting existed could never use it. Worse, a BUILD plan keeps
the verification commands it was written with in each queued job: changing the settings alone
leaves those commands wrong.

## Decision

1. **`vibey config refresh` re-reads named tables**, `gates` by default. Only `gates`, `build`,
   `design`, `visual`, `notifications` and `telemetry` may be named. Tables that widen what a
   session can reach, spend or send off the machine are not refreshable, and caps stay with
   `vibey budget`. It shows the difference and writes only with `--yes`, from the host only.
2. **It refuses to leave queued work behind.** It refuses while a worker is running for the
   project or a job is leased, and when unfinished jobs have test commands that break the new
   declaration.
3. **`--replan` moves BUILD to the next cycle's BUILD.** In one transaction it writes the
   settings, cancels the cycle's unfinished jobs, withdraws its open gates and queues
   `build.decompose` for the next cycle with the accepted spec. A new cycle, as the review
   loop-back uses, so no job or item key is written twice. It counts toward `max_cycles`.
4. **The record names keys, not values.** `ProjectConfigRefreshed` holds the tables and keys
   that changed, whether BUILD was planned again, the reason and who.

## Consequences

- Spend caps are per cycle, so a new cycle starts with the whole cap again. The preview says
  what the old cycle spent; `--yes` accepts that.
- The new cycle builds from the checkout, not from the old cycle's integration branch. The old
  branches are kept.
- The next cycle's spec file is written before the transaction. If the transaction fails the
  file is left, and nothing reads it until that cycle is planned.
