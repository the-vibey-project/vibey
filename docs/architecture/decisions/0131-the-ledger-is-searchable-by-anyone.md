# 0131 — The ledger is searchable by anyone: one search for every searcher, humans first

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 7.a, 7.b, 7.c, 10.f · **Related:** ADR-0003, ADR-0032, ADR-0033, ADR-0055 ·
**Issue:** [#527](https://github.com/the-vibey-project/vibey/issues/527) · **Evidence:** `develop` at `dea036e7d`; parts below are unbuilt, and each is marked

**Owes:** nothing new as conduct. The rule is 7.a, which is ratified (`docs/governance/doctrines.md:74`); this record is its mechanism (ADR-0020).

## Context

7.a ends: "no privileged reader, no gated truth." It also asks for an explorer made for human reading first and machine reading after.

In the tree:

- `vibey ledger search` searches one project (the latest by default), prints readable lines, and takes `--json`;
- the search port can already search every project in a deployment (`search_all`, `src/vibey/application/engine/services/interfaces/ledger_search_interface.py:28`), but no command calls it from `vibey ledger search`;
- `vibey ledger export` writes the public, redacted projection, and `vibey ledger site` builds a static surface from it with no database;
- `ledger site` builds JSON only. Without `--json-only` it refuses, because the human-first pages are not built (`src/vibey/cli/engine/services/ledger_site_command.py:44-47`).

## Decision

1. Whoever holds a ledger can search it with the same command. One project today; searching a whole deployment from the command line is [#639](https://github.com/the-vibey-project/vibey/issues/639), open.
2. A published shard is readable with no database: `vibey ledger export`, then `vibey ledger site --from FILE --out DIR --json-only`.
3. Humans first: readable output by default, JSON on request. The static site does not yet meet this.
4. No privileged reader: the public projection is one policy for everyone, and what it withholds is counted and named (`docs/guides/ledger-publication.md`, "How to check what was left out").

## Consequences

- Search must stay usable as the ledger grows; the search indexes (`0012_event_search_indexes.sql`) and partitioning (`0013_ledger_partitioning.sql`) serve that.
- The human-first record pages are an open obligation under 7.a. The explorer issue, [#137](https://github.com/the-vibey-project/vibey/issues/137), is closed, and these pages are not in the tree.
- The search and site commands ship in the one distribution (ADR-0037), so the surface stays available to anyone who installs it.

## Alternatives rejected

- **A hosted log-search product:** 10.e and 8.b; the family has its own, self-hosted.
- **Search for operators only:** 7.a allows no privileged reader.
- **JSON only, as the finished form:** 7.a puts human reading first.
