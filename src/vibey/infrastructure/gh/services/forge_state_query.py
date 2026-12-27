# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from vibey.infrastructure.gh.models.forge_snapshot_interface_support import (
    ForgeSnapshotInterfaceSupport,
)
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
from vibey.infrastructure.gh.models.state_as_of import StateAsOf
from vibey.infrastructure.gh.services.forge_class import ForgeClass
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.forge_state_query_interface import (
    ForgeStateQueryInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_query_interface import (
    SnapshotQueryInterface,
)
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)


class ForgeStateQuery(ForgeStateQueryInterface, SnapshotQueryInterface):
    """Answers "what did this object look like then?" from a snapshot's own records.

    An object's state as of a moment is its latest record with a `captured_at` at or before
    that moment; records are only appended, so an earlier state is followed, never lost. Moments
    are compared as moments, not as strings, and equal ones resolve to the later line, because
    file order is append order. Every record passes through the store's checks on the way, so a
    tampered file is refused rather than answered from.
    """

    def __init__(self, store: SnapshotStoreInterface) -> None:
        self._store = store

    def state(self, forge_class: str, native_id: str, as_of: str) -> StateAsOf:
        wanted = ForgeSnapshot.moment(as_of)
        ForgeClass.named(forge_class)
        recorded = False
        best: Mapping[str, Any] | None = None
        best_at: datetime | None = None
        for record in self._store.records(forge_class):
            if record["native_id"] != native_id:
                continue
            recorded = True
            seen = ForgeSnapshot.moment(record["captured_at"])
            if seen <= wanted and (best_at is None or seen >= best_at):
                best, best_at = record, seen
        manifest = self._store.manifest() or {}
        last = manifest.get("captured_at")
        if best is not None:
            return StateAsOf(ForgeSnapshotInterfaceSupport.STATE_FOUND, native_id, best, last)
        return StateAsOf(
            ForgeSnapshotInterfaceSupport.STATE_BEFORE_FIRST
            if recorded
            else ForgeSnapshotInterfaceSupport.STATE_UNKNOWN,
            native_id,
            None,
            last,
        )

    def issue(self, number: int, as_of: str) -> StateAsOf:
        ForgeSnapshot.moment(as_of)
        ids = {
            record["native_id"]
            for record in self._store.records("issue")
            if record["payload"].get("number") == number
        }
        if len(ids) > 1:
            raise SnapshotStoreError(
                f"issue number {number} appears under several native ids: {', '.join(sorted(ids))}"
            )
        if not ids:
            manifest = self._store.manifest() or {}
            return StateAsOf(
                ForgeSnapshotInterfaceSupport.STATE_UNKNOWN, "", None, manifest.get("captured_at")
            )
        return self.state("issue", ids.pop(), as_of)
