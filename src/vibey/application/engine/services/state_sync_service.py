# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.application.engine.models.state_sync import StateSync
from vibey.application.engine.models.sync_plan import SyncPlan
from vibey.application.engine.services.interfaces.state_cipher_interface import StateCipherInterface
from vibey.application.engine.services.interfaces.state_remote_interface import StateRemoteInterface
from vibey.application.engine.services.interfaces.state_store_interface import StateStoreInterface
from vibey.application.engine.services.interfaces.state_sync_service_interface import (
    StateSyncServiceInterface,
)
from vibey.domain.engine.models.exported import Exported
from vibey.domain.engine.models.remote_head import RemoteHead
from vibey.domain.engine.models.remote_moved import RemoteMoved
from vibey.domain.engine.models.schema_mismatch import SchemaMismatch
from vibey.domain.engine.models.state_moved import StateMoved
from vibey.domain.engine.models.state_sync_refused import StateSyncRefused
from vibey.domain.engine.models.sync_state import SyncState
from vibey.domain.engine.services.interfaces.snapshot_codec_interface import SnapshotCodecInterface
from vibey.domain.engine.services.interfaces.snapshot_differ_interface import (
    SnapshotDifferInterface,
)
from vibey.domain.engine.services.interfaces.state_merger_interface import StateMergerInterface
from vibey.domain.engine.services.snapshot import Snapshot
from vibey.domain.engine.services.snapshot_codec import SnapshotCodec
from vibey.domain.engine.services.snapshot_differ import SnapshotDiffer
from vibey.domain.engine.services.state_merger import StateMerger
from vibey.domain.engine.services.sync_report import SyncReport


class StateSyncService(StateSyncServiceInterface):
    """Implements `interfaces/state_sync.py::StateSyncServiceInterface`."""

    def __init__(
        self,
        store: StateStoreInterface,
        remote: StateRemoteInterface,
        cipher: StateCipherInterface,
        *,
        codec: SnapshotCodecInterface | None = None,
        merger: StateMergerInterface | None = None,
        differ: SnapshotDifferInterface | None = None,
        attempts: int = StateSync.ATTEMPTS,
    ) -> None:
        if attempts < 1:
            raise ValueError("a sync needs at least one attempt")
        self._store = store
        self._remote = remote
        self._cipher = cipher
        self._codec = codec or SnapshotCodec()
        self._merger = merger or StateMerger(self._codec.specs)
        self._differ = differ or SnapshotDiffer(self._codec.specs)
        self._attempts = attempts

    def _open(self, sealed: bytes) -> Snapshot:
        typed: Snapshot = self._codec.decode(self._cipher.open(sealed))
        return typed

    async def _base(self, head: RemoteHead | None, theirs: Snapshot | None) -> Snapshot | None:
        commit = await self._store.base(self._remote.name)
        if commit is None:
            return None
        if head is None:
            raise StateSyncRefused(
                f"{self._remote.name} is gone, but this database last synced with its commit "
                f"{commit[:12]}: restore the branch, or run `vibey state forget` to start it "
                "again from this database"
            )
        if commit == head.commit:
            return theirs
        sealed = await self._remote.at(commit)
        if sealed is None:
            raise StateSyncRefused(
                f"{self._remote.name} no longer reaches {commit[:12]}, the commit this database "
                "last synced with, so a three-way merge has no base: run `vibey state forget` "
                "to merge the two ends as a first sync"
            )
        return self._open(sealed)

    async def plan(self) -> SyncPlan:
        """Read both ends and merge them, writing nothing."""
        head = await self._remote.head()
        theirs = self._open(head.data) if head is not None else None
        base = await self._base(head, theirs)
        mine = await self._store.snapshot()
        outcome = self._merger.merge(base, mine, theirs)
        local = self._differ.diff(mine, outcome.merged)
        push = theirs is None or self._codec.encode(outcome.merged) != self._codec.encode(theirs)
        return SyncPlan(head, theirs, outcome, local, push)

    def _report(
        self, state: SyncState, plan: SyncPlan, commit: str | None, *, pushed: bool = False
    ) -> SyncReport:
        return SyncReport(
            state=state,
            remote=self._remote.name,
            pulled=plan.local.count(),
            pushed=pushed,
            to_push=plan.push and not pushed,
            commit=commit,
            rows=plan.outcome.merged.row_count,
            conflicts=plan.outcome.conflicts,
        )

    async def status(self) -> SyncReport:
        plan = await self.plan()
        commit = plan.head.commit if plan.head else None
        if plan.outcome.conflicts:
            return self._report(SyncState.CONFLICT, plan, commit)
        if plan.local.empty and not plan.push:
            return self._report(SyncState.IN_SYNC, plan, commit)
        return self._report(SyncState.PENDING, plan, commit)

    async def sync(self, *, push: bool = True) -> SyncReport:
        for _ in range(self._attempts):
            plan = await self.plan()
            head = plan.head.commit if plan.head else None
            if plan.outcome.conflicts:
                return self._report(SyncState.CONFLICT, plan, head)
            if not plan.local.empty:
                try:
                    await self._store.apply(plan.local)
                except StateMoved:
                    continue
            if head is not None:
                await self._store.set_base(self._remote.name, head)
            if not plan.push or not push:
                quiet = plan.local.empty and not plan.push
                return self._report(SyncState.IN_SYNC if quiet else SyncState.SYNCED, plan, head)
            sealed = self._cipher.seal(self._codec.encode(plan.outcome.merged))
            try:
                commit = await self._remote.push(sealed, head)
            except RemoteMoved:
                continue
            await self._store.set_base(self._remote.name, commit)
            return self._report(SyncState.SYNCED, plan, commit, pushed=True)
        raise StateSyncRefused(
            f"gave up after {self._attempts} attempts: {self._remote.name} or this database "
            "changed under every one; nothing is half-written, so the next sync starts clean"
        )

    async def export(self) -> bytes:
        mine = await self._store.snapshot()
        base = await self._store.base(self._remote.name)
        return self._cipher.seal(self._codec.encode_export(Exported(mine, self._remote.name, base)))

    async def restore(self, sealed: bytes) -> SyncReport:
        exported = self._codec.decode_export(self._cipher.open(sealed))
        if not await self._store.is_empty():
            raise StateSyncRefused("an export is restored only into a database with no rows")
        here = await self._store.snapshot()
        if exported.snapshot.schema != here.schema:
            raise SchemaMismatch(
                "the export and this database have applied different migrations: "
                "migrate this one to the export's, then restore"
            )
        changes = self._differ.diff(here, exported.snapshot)
        if not changes.empty:
            await self._store.apply(changes)
        await self._store.set_base(exported.remote, exported.base)
        return SyncReport(
            state=SyncState.SYNCED,
            remote=exported.remote,
            pulled=changes.count(),
            commit=exported.base,
            rows=exported.snapshot.row_count,
        )

    async def forget(self) -> None:
        await self._store.set_base(self._remote.name, None)
