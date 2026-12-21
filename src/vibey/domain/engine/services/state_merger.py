# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import Decimal

from vibey.domain.engine.models.conflict_rule import ConflictRule
from vibey.domain.engine.models.merge_outcome import MergeOutcome
from vibey.domain.engine.models.schema_mismatch import SchemaMismatch
from vibey.domain.engine.services.conflict import Conflict
from vibey.domain.engine.services.interfaces.state_merger_interface import StateMergerInterface
from vibey.domain.engine.services.snapshot import Snapshot
from vibey.domain.engine.services.state_sync_support import StateSyncSupport
from vibey.domain.engine.services.table_spec import TableSpec

type JsonValue = None | bool | int | Decimal | str | list[JsonValue] | dict[str, JsonValue]
type Row = Mapping[str, JsonValue]


class StateMerger(StateMergerInterface):
    """The three-way merge. Declared by
    `interfaces/state_sync_interface.py::StateMergerInterface`."""

    def __init__(self, specs: Sequence[TableSpec] = StateSyncSupport.TABLES) -> None:
        self._specs = tuple(specs)

    def merge(self, base: Snapshot | None, mine: Snapshot, theirs: Snapshot | None) -> MergeOutcome:
        """Merge `mine` and `theirs` against `base`; None is a snapshot with no rows."""
        if theirs is not None and theirs.schema != mine.schema:
            raise SchemaMismatch(
                "the two ends have applied different migrations "
                f"(here: {(mine.schema or ('none',))[-1]}, "
                f"there: {(theirs.schema or ('none',))[-1]}): "
                "run `vibey migrate` on the one behind, then sync"
            )
        empty = Snapshot(mine.schema)
        base_, theirs_ = base or empty, theirs or empty
        tables: dict[str, dict[str, Row]] = {}
        conflicts: list[Conflict] = []
        for spec in self._specs:
            b, m, t = base_.rows(spec.name), mine.rows(spec.name), theirs_.rows(spec.name)
            merged: dict[str, Row] = {}
            for key in sorted(set(b) | set(m) | set(t)):
                row, reason = self._row(spec, b.get(key), m.get(key), t.get(key))
                if reason:
                    conflicts.append(Conflict(spec.name, key, reason))
                if row is not None:
                    merged[key] = row
            if merged:
                tables[spec.name] = merged
        return MergeOutcome(Snapshot(mine.schema, tables), tuple(conflicts))

    def _row(
        self, spec: TableSpec, b: Row | None, m: Row | None, t: Row | None
    ) -> tuple[Row | None, str]:
        if spec.append_only:
            return self._appended(b, m, t)
        if m == t:
            return m, ""
        if m == b:
            return t, ""
        if t == b:
            return m, ""
        if spec.rule is ConflictRule.MINE:
            return m, ""
        if spec.rule is ConflictRule.THEIRS:
            return t, ""
        if spec.rule is ConflictRule.NEWEST and m is not None and t is not None:
            newer = self._newer(m.get(spec.newest_by), t.get(spec.newest_by))
            if newer is not None:
                return (m if newer else t), ""
            return m, f"changed at both ends with the same {spec.newest_by}"
        if m is None or t is None:
            return m, "deleted at one end and changed at the other"
        return m, "changed differently at both ends"

    @staticmethod
    def _appended(b: Row | None, m: Row | None, t: Row | None) -> tuple[Row | None, str]:
        """A ledger row: present at either end, it is the same row at every end it is at."""
        if b is not None and (m != b or t != b):
            return m, "a ledger row was changed or removed: the ledger is append-only"
        if m is not None and t is not None and m != t:
            return m, (
                "the ledger diverged: the two ends appended different events at this seq; "
                "the hash chain runs over seq, so neither can be renumbered"
            )
        return (m if m is not None else t), ""

    @staticmethod
    def _newer(mine: JsonValue, theirs: JsonValue) -> bool | None:
        """Whether mine is the newer, None when neither is; a missing time is the oldest."""
        if mine == theirs:
            return None
        if mine is None or theirs is None:
            return theirs is None
        try:
            mine_at = datetime.fromisoformat(str(mine))
            theirs_at = datetime.fromisoformat(str(theirs))
        except ValueError:
            return None
        if (mine_at.tzinfo is None) != (theirs_at.tzinfo is None) or mine_at == theirs_at:
            # A time without its offset is not comparable with one that has it.
            return None
        return mine_at > theirs_at
