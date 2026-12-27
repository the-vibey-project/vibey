# 0134 — Every persistence access goes through the ORM seam

**Status:** proposed — the seam is being built under epic #1030; the operator ratifies by merging · **Date:** 2026-12-27 ·
**Cites:** sub-doctrines 9.b, 9.n, 10.e · **Related:** ADR-0002, ADR-0016, ADR-0017, ADR-0018, ADR-0020, ADR-0044, ADR-0055, ADR-0117 ·
**Issues:** [#1030](https://github.com/the-vibey-project/vibey/issues/1030), [#771](https://github.com/the-vibey-project/vibey/issues/771) ·
**Evidence:** branch `feat/595-job-repo-orm-seam` ([#2556](https://github.com/the-vibey-project/vibey/pull/2556)), unmerged when this was written, and the asyncpg ratchet stacked on it ([#2676](https://github.com/the-vibey-project/vibey/pull/2676)); `.importlinter` contract `driver-confined`; `tests/meta/raw_sql_budget.json`

This record replaces the unnumbered draft `docs/plans/qwenstorm-3.0.0/specs/ADR-orm.md` as the governing text. The draft stays as the storm's specification, and where the two differ, this one says what the tree does.

## Context

vibey reached PostgreSQL through raw asyncpg: one pool, handed to adapters that each wrote their own `$n` SQL. A typed SQLAlchemy mapping of the schema existed beside it and nothing in production used it. Two ways into one database meant statements that could not be composed, connections opened behind any declared seam, and tests that substituted the database by patching an import, which sub-doctrine 9.b forbids.

## Decision

1. **One seam.** Every read and write of vibey's PostgreSQL goes through `PostgresOrmInterface` (`infrastructure/engine/repositories/`), which gives out a connection, a transaction, an autocommit connection or a session. Repositories take the seam in their constructor. `build_app` builds one and opens no asyncpg pool.
2. **SQLAlchemy 2 async over asyncpg; one mapping.** The models in `orm_models.py` are the only mapping of the schema. The queue, the ledger, the gates and the locks are written as SQLAlchemy Core statements, one statement each, so that `FOR UPDATE SKIP LOCKED` and the lease fence stay visible. Enum, JSONB and advisory-key values bind through their column's type: the dialect renders an untyped string as `VARCHAR`, which PostgreSQL will not cast to an enum.
3. **The engine is the family's.** Async engines come from `AsyncEngineFactory` (10.e).
4. **Migrations stay checksummed SQL files.** No `create_all` and no generated DDL. The mapping follows the schema, never the other way round.
5. **The ledger stays append-only, and says so.** The database rules remain the backstop (ADR-0055). The seam also refuses an `UPDATE` or `DELETE` of `event` before it is sent.
6. **The driver is confined and the raw SQL only shrinks.** `[tool.vibey.layout.driver]` names every module that may import asyncpg. The `driver-confined` contract fails on a new import, and on a listed one that is gone. `tests/meta/raw_sql_budget.json` counts SQL strings, `text()`, `DDL()`, `exec_driver_sql` and `get_raw_connection` per file, and fails on any difference.
7. **Persistence is infrastructure.** `domain`, `application` and `tui` import no ORM and no driver.
8. **Tests substitute at the seam**, with a fake that implements it, never by patching an import.

## Exemptions this record proposes

Merging this record accepts these two, which the SQLAlchemy API cannot express:

- **The job-ready LISTEN.** A notification arrives whenever the server sends it, and SQLAlchemy has no API to receive one. `PostgresJobReadyNotifier` takes its connection from the family's factory, calls only `add_listener` and `remove_listener` on the driver connection, and sends no SQL.
- **Migration scripts.** A migration file holds many statements, and the dialect prepares every statement it executes, which PostgreSQL refuses for more than one. `PostgresMigrator` runs each checksummed file on the driver connection, inside the SQLAlchemy connection's own transaction. It imports nothing from the driver.

## Open: exemptions that need an operator ruling

Nothing below is decided by this record. Each stays in the ratchet's debt list or raw-SQL budget until the operator rules, and merging this record does not accept it.

| What | Why it is not a mechanical move | The choice |
|---|---|---|
| The second LISTEN site: `LedgerAnnouncements` and the `asyncpg.connect` that `serve_command` hands it | It is a LISTEN too, and the draft allowed exactly one module | Exempt it, or fold both channels into one listener |
| `local_auth_probe`, `passwordless_reach_probe` | They dial chosen hosts as chosen roles with an empty password, to see whether authentication refuses, and tell the driver's authentication errors apart | Exempt as security probes, or build them on per-probe engines |
| `owner_migration`, `database_role_reconciler`, `ledger_guard_inspector`, `database_security_checks` (type only, through the inspector), `passfile_connector` | Owner-role DDL, grants and catalog reads in SQL that Core does not express, on a connection the caller owns | Exempt as administrative SQL, or run it on an `AsyncConnection` through `exec_driver_sql`, which keeps the SQL and changes only the carrier |
| The driver connection handed to the guard in `postgres_resources_factory` and `database_check` | It follows from the row above | Goes when the row above goes |

The raw-SQL budget also counts sites outside this decision's subject (the family's own `bootstrap` database layer, the `gh` impact map, `local_database_setup`'s `psql` script, and message strings the census reads as SQL). The budget holds them where they are; this record does not rule on them.

## Consequences

**Good.** One declared way into the database. Statements are typed and composable, and a test substitutes one seam.

**Bad.** Statement shapes now depend on SQLAlchemy's compiler, so each needs a test against a real PostgreSQL. Two driver paths remain by necessity, and more remain until the open table is ruled on.

## Alternatives rejected

- **Keep raw asyncpg for the queue and the ledger.** Their contracts (`SKIP LOCKED`, the append-only rules, transactional `pg_notify`) are all expressible in Core, and keeping two ways in is what left the mapping unused.
- **ORM sessions everywhere.** A unit of work adds nothing to a single-statement claim and hides the statement that matters.
- **Alembic autogenerate or `create_all`.** Either makes the models the schema's authority and ends the checksummed, forward-only record.
- **psycopg under SQLAlchemy.** It changes the driver every deployment carries for no capability the queue lacks.
