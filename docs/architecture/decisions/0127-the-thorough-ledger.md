# 0127 — The thorough ledger: record all that can be recorded, redact what must be, and record the redaction

**Status:** proposed — needs operator ratification · **Date:** 2026-12-25 ·
**Cites:** sub-doctrines 7.c, 8.g, 10.f · **Related:** ADR-0003, ADR-0033, ADR-0040, ADR-0055 ·
**Issue:** [#525](https://github.com/the-vibey-project/vibey/issues/525) · **Evidence:** `develop` at `c16ddc7c8`; parts below are built and parts are filed and unbuilt, and each is marked

**Owes:** nothing new as conduct. The rule is 7.c, which is ratified (`docs/governance/doctrines.md:84`); this record is its mechanism (ADR-0020). ADR-0003 noted that the append-only rule had no sub-doctrine yet; 7.c now states that the ledger stays append-only.

## Context

7.c: "secrets, credentials and people's private details are redacted where they would appear, and the redaction is itself recorded — never a silent omission."

The ledger is append-only by triggers that refuse `UPDATE`, `DELETE` and `TRUNCATE` (`src/vibey/infrastructure/engine/db/migrations/0016_ledger_append_only_guard.sql:31-37`; ADR-0055). Event kinds are `EventKind` (`src/vibey/domain/engine/models/event_kind.py:6`).

What redacts today:

- `CredentialRedactor.redact_payload` replaces secret-named keys and credential-shaped text (`src/vibey/infrastructure/engine/services/credential_redactor.py:54`). It runs on ledger appends (`repositories/connection_event_appender.py:44`), log lines (`services/engine_logging.py:46`) and wire logs.
- It covers credentials only, and records nothing about what it replaced.
- The surface lanes go further for their own events: they record a `redactions` list with a path and a class, including a personal class (`src/vibey/domain/engine/services/surface_request_redactor.py`, `models/redaction_class.py`).

## Decision

1. The ledger holds every job, run, turn, tool call, decision, capacity signal, cost, measurement (8.g) and outcome, with its time, its actor and its evidence, written by the component that did it as it happens, never reconstructed after.
2. A happening with no event kind is a gap, tracked like a defect (10.f), never waived as a saving. Filed and open: RabbitMQ job events ([#628](https://github.com/the-vibey-project/vibey/issues/628), [#629](https://github.com/the-vibey-project/vibey/issues/629)) and local-model turns from CLI clients ([#634](https://github.com/the-vibey-project/vibey/issues/634)).
3. Secrets, credentials and people's private details are replaced where they would appear. Extending this to private details on every ledger write is [#636](https://github.com/the-vibey-project/vibey/issues/636), open.
4. Each redaction is recorded in the payload's `_redactions` field as a path and a class, never the value. Writing that field on every append is [#637](https://github.com/the-vibey-project/vibey/issues/637), open.
5. Append-only: completeness grows by new events; a correction is a new event that supersedes the old one.
6. Publication is a separate policy: the export withholds kinds that are not on its allowlist and counts what it withheld (`docs/guides/ledger-publication.md`). By the operator's ruling of 2026-10-24 (#668 item 11, [#1723](https://github.com/the-vibey-project/vibey/issues/1723)) it publishes `_redactions`, paths and classes only, with private path segments replaced (`src/vibey/domain/engine/services/publication_policy.py:27-32`, `:381`). That policy is built; it has nothing to publish for an event whose writer recorded no redaction.

## Consequences

- The ledger grows with every component. Partitioning (`0013_ledger_partitioning.sql`) and the search indexes (`0012_event_search_indexes.sql`) carry some of that growth.
- Every new component adds its event kinds, and readers stay forward-compatible with kinds they do not know.
- Until #636 and #637 land, the 7.c boundary is met in part: credentials are redacted silently, and personal details outside the surface events are not redacted by this mechanism.

## Alternatives rejected

- **Log files as the record:** not append-only, not shared, not queryable.
- **Sampling or aggregating events to save space:** what is not held is a gap, not a saving (7.c).
- **Dropping a sensitive field without a trace:** 7.c forbids a silent omission.
