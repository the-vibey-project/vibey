# 0132 — Stored vocabularies are read forward-compatibly and written strictly

**Status:** proposed — the mechanism is already in the tree; the record needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 7.c, 10.f · **Related:** ADR-0003, ADR-0016, ADR-0025, ADR-0054, ADR-0055, ADR-0078 ·
**Issue:** [#527](https://github.com/the-vibey-project/vibey/issues/527) · **Evidence:** commits `41ff00e12` and `562131396`; `src/vibey/domain/engine/services/stored_value_parser.py`

**Owes:** nothing new as conduct. This records a rule the code already follows (ADR-0020).

## Context

During a rolling upgrade, or after a rollback, an older worker reads rows that a newer vibey wrote. Readers once parsed `event.kind` with the closed `EventKind(...)`, so one unknown row raised `ValueError` in every older worker that met it (commit `41ff00e12`, vibey#275). The same was true of engine ids, phases, provenance, job states and circuit states (commit `562131396`, vibey#287).

## Decision

1. A reader parses a stored vocabulary with a `StoredValueParser`. A known value is its member; anything else is an `Unrecognized…` value that carries the stored text verbatim. The parser never raises and never drops the value.
2. Consumers match members by identity. Anything only a member has needs a type check first, which the type checker enforces.
3. Writers take the member type, so vibey only writes values it knows.
4. Retiring a member never breaks a stored row. Its text is still read and is never written again: the retired engine `cursorloop` (ADR-0078, `RETIRED_ENGINES` in `src/vibey/domain/engine/services/engine.py:29`) reads as an unrecognized engine id.

## Consequences

- Every new closed vocabulary stored in a shared column gets a parser and an `Unrecognized…` type in the same change.
- No stored row is migrated to a new spelling; the ledger stays append-only (7.c, ADR-0055).
- One stated exception: a worker claiming a job reads its phase and state strictly, so it is never handed a job it cannot vouch for, while `vibey queue list` and the priority store read leniently (ADR-0054). The rule here governs readers of shared history.

## Alternatives rejected

- **Rewriting old rows on upgrade:** the ledger is append-only, and both versions run during a rolling upgrade.
- **Raising on an unknown value:** one row would stop every older worker that reads it.
- **Dropping an unknown value:** a silent omission (7.c).
