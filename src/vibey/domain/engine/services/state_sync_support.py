# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Mapping
from decimal import Decimal
from typing import Final

from vibey.domain.engine.models.conflict_rule import ConflictRule
from vibey.domain.engine.services.canonical_json import CanonicalJson
from vibey.domain.engine.services.interfaces.state_sync_support_interface import (
    StateSyncSupportInterface,
)
from vibey.domain.engine.services.table_spec import TableSpec

type JsonValue = None | bool | int | Decimal | str | list[JsonValue] | dict[str, JsonValue]
type Row = Mapping[str, JsonValue]


class StateSyncSupport(StateSyncSupportInterface):
    """The state sync: one vibey database's rows, kept the same at both ends (ADR-0086).

    `vibey state sync` keeps a local database and an encrypted copy of it on the repository's
    `vibey-state` branch the same, in both directions. This module is the pure half: what a
    snapshot of the database is, how three of them merge, and what changes one into another.
    Reading the database, the branch and the key is infrastructure's.

    **Snapshot.** Every synced table's rows, each row a JSON object exactly as PostgreSQL's
    `to_jsonb` renders it, keyed by its primary key; and the migrations the database has
    applied. Numbers stay exact (`Decimal`, never `float`), and a snapshot has one canonical
    encoding, so two equal snapshots are equal bytes and a digest says whether anything changed.

    **Merge.** Three-way, against the snapshot both ends last agreed on (the base). A row only
    one end changed takes that end's change; a row both ends changed to the same thing takes
    it; a row both ends changed differently is resolved by its table's declared rule:
    `newest` (by a declared timestamp column), `mine`, `theirs` or `refuse`. The ledger is never
    resolved by a rule: its rows are append-only and its hash chain runs over `seq`, so two
    ends that appended different events at the same `seq` have diverged, and the merge says so
    and changes nothing (10.f: no silent partial).

    **Idempotent.** Merging a database with the branch it just synced with changes nothing at
    either end; a second run finds nothing to pull and nothing to push.
    """

    FORMAT: Final = "vibey-state/1"

    EXPORT_FORMAT: Final = "vibey-state-export/1"

    TABLES: Final[tuple[TableSpec, ...]] = (
        TableSpec("project", ("id",), ConflictRule.NEWEST, "updated_at"),
        TableSpec("event", ("project_id", "seq"), append_only=True),
        TableSpec(
            "job",
            ("id",),
            ConflictRule.NEWEST,
            "updated_at",
            sequences=(("bump_seq", "job_bump_seq"),),
        ),
        TableSpec("job_dependency", ("job_id", "depends_on_job_id")),
        TableSpec("work_item", ("project_id", "cycle", "item_id")),
        TableSpec("open_item", ("item_id",), deferred=("superseded_by",)),
        TableSpec("handoff", ("handoff_id",)),
        TableSpec("engine_health", ("project_id", "engine_id"), ConflictRule.MINE),
        TableSpec("rotation_cursor", ("project_id", "engine_id"), ConflictRule.MINE),
        TableSpec("human_gate", ("gate_id",), ConflictRule.NEWEST, "answered_at"),
        TableSpec("artifact", ("artifact_id",)),
        TableSpec("budget_ledger", ("project_id", "cycle", "phase", "engine_id")),
        TableSpec(
            "triaged_ticket",
            ("repository", "issue_number"),
            ConflictRule.NEWEST,
            "updated_at",
            sequences=(("bump_seq", "triaged_ticket_bump_seq"),),
        ),
    )

    NOT_SYNCED: Final[frozenset[str]] = frozenset(
        {
            "schema_migration",
            "event_seq",
            "state_sync",
            "acp_session",
            "acp_session_event",
            # One deployment's lanes and its own broker: an intent record or a parked request
            # means nothing to another machine, and its payload should not leave this one.
            "surface_operation",
            "surface_dead_letter",
            # Dispatches not yet handed to this deployment's broker: publishing them from
            # another machine would deliver the job twice.
            "job_outbox",
            # A second copy of events, which are synced; each deployment seals its own.
            "ledger_segment",
            # Chains of what one deployment captured: two deployments' chains for one
            # repository would claim the same positions, so they are not merged.
            "forge_record",
            "forge_capture",
        }
    )

    @classmethod
    @functools.cache
    def canonical(cls) -> CanonicalJson:
        return CanonicalJson()
