# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1573: a forge capture reaches the ledger, and a re-run writes nothing new."""

import asyncio
import json
from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path
from typing import Any

import asyncpg
import pytest

from tests.fakes.forge_records import InMemoryForgeRecordSink
from tests.infrastructure.db.migrated_database import MigratedDatabase
from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow
from vibey.application.engine.services.interfaces.forge_record_sink_interface import (
    ForgeRecordSinkInterface,
)
from vibey.infrastructure.engine.repositories.ledger_snapshot_store import LedgerSnapshotStore
from vibey.infrastructure.engine.repositories.postgres_forge_record_repository import (
    PostgresForgeRecordRepository,
)
from vibey.infrastructure.gh.models.forge_read import ForgeRead
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError
from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.snapshot_store_interface import (
    SnapshotStoreInterface,
)

REPO = "o/r"
TOKEN = "ghp_" + "a1B2" * 9


class _Reader:
    forge = "forgejo"
    repository = REPO

    def __init__(self, **observations: list[tuple[str, dict[str, Any]]]) -> None:
        self.observations = observations

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        return ForgeRead(forge_class, forge_class, tuple(self.observations.get(forge_class, ())))


def _clock() -> Any:
    ticks = count()
    return lambda: datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=next(ticks))


def _reader() -> _Reader:
    return _Reader(
        issue=[("1", {"title": "one", "weight": 1e30}), ("2", {"title": "two"})],
        label=[("7", {"name": "bug"})],
    )


def _in_thread(sink: ForgeRecordSinkInterface) -> tuple[LedgerSnapshotStore, Any]:
    """The store is synchronous, so a capture runs in a thread and its I/O on this loop."""
    loop = asyncio.get_running_loop()

    def run(coroutine: Coroutine[Any, Any, Any]) -> Any:
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=60)

    store = LedgerSnapshotStore(sink, forge="forgejo", repository=REPO, run=run)

    async def capture(reader: _Reader, clock: Any) -> dict[str, Any]:
        snapshot = ForgeSnapshot(reader, store, clock=clock)
        return await asyncio.to_thread(snapshot.capture)

    return store, capture


@pytest.fixture(params=["memory", "postgres"])
async def sink(request: pytest.FixtureRequest, migrated_pool: MigratedDatabase) -> Any:
    if request.param == "memory":
        return InMemoryForgeRecordSink()
    # The migrated schema as the application role, so a missing grant fails here.
    return PostgresForgeRecordRepository(migrated_pool)


async def test_records_reach_the_ledger_and_a_rerun_writes_nothing_new(sink: Any) -> None:
    store, capture = _in_thread(sink)
    assert isinstance(store, SnapshotStoreInterface)
    clock = _clock()

    first = await capture(_reader(), clock)
    held = {name: await sink.chain("forgejo", REPO, name) for name in ("issue", "label")}
    second = await capture(_reader(), clock)

    assert first["classes"]["issue"]["appended"] == 2
    assert [len(held["issue"]), len(held["label"])] == [2, 1]
    assert second["classes"]["issue"]["appended"] == 0
    assert second["classes"]["issue"]["unchanged"] == 2
    assert second["classes"]["issue"]["head"] == first["classes"]["issue"]["head"]
    for name, lines in held.items():
        assert await sink.chain("forgejo", REPO, name) == lines
    assert await asyncio.to_thread(store.manifest) == second


async def test_a_record_in_the_ledger_is_the_record_the_file_store_writes(
    sink: Any, tmp_path: Path
) -> None:
    _, capture = _in_thread(sink)
    await capture(_reader(), _clock())
    ForgeSnapshot(
        _reader(), JsonlSnapshotStore(tmp_path, forge="forgejo", repository=REPO), clock=_clock()
    ).capture()

    lines = (tmp_path / "issue.jsonl").read_text(encoding="utf-8").splitlines()
    assert list(await sink.chain("forgejo", REPO, "issue")) == lines


async def test_appending_nothing_writes_nothing(sink: Any) -> None:
    assert await sink.append(()) == 0


async def test_a_changed_object_extends_the_chain_read_back_from_the_ledger(sink: Any) -> None:
    store, capture = _in_thread(sink)
    clock = _clock()
    await capture(_reader(), clock)
    changed = _reader()
    changed.observations["issue"] = [("1", {"title": "one, edited"})]

    again, capture_again = _in_thread(sink)
    manifest = await capture_again(changed, clock)

    records = await asyncio.to_thread(lambda: list(again.records("issue")))
    assert manifest["classes"]["issue"]["records"] == 3
    assert records[2]["prev"] == records[1]["sha256"]


async def test_a_credential_is_redacted_before_the_record_is_sealed(sink: Any) -> None:
    store, capture = _in_thread(sink)
    await capture(_Reader(issue=[("1", {"body": f"token {TOKEN}"})]), _clock())

    (line,) = await sink.chain("forgejo", REPO, "issue")
    assert TOKEN not in line and "REDACTED" in line
    assert len(await asyncio.to_thread(lambda: list(store.records("issue")))) == 1


async def test_a_damaged_chain_is_never_read_or_extended() -> None:
    sink = InMemoryForgeRecordSink()
    sink.rows["x"] = ForgeRecordRow(
        forge="forgejo",
        repository=REPO,
        forge_class="issue",
        position=1,
        native_class="issue",
        native_id="1",
        captured_at=datetime(2026, 1, 1, tzinfo=UTC),
        payload_sha256="0" * 64,
        prev=None,
        sha256="0" * 64,
        record="{}",
    )
    store, _ = _in_thread(sink)
    with pytest.raises(SnapshotStoreError, match="forge_record issue position 1"):
        await asyncio.to_thread(store.chain, "issue")


async def test_a_manifest_that_is_not_one_is_refused() -> None:
    sink = InMemoryForgeRecordSink()
    store, _ = _in_thread(sink)
    assert await asyncio.to_thread(store.manifest) is None
    await sink.append_manifest("forgejo", REPO, "2026-01-01T00:00:00Z", json.dumps({}))
    with pytest.raises(SnapshotStoreError, match="manifest"):
        await asyncio.to_thread(store.manifest)


async def test_the_ledger_refuses_a_rewrite(
    migrated_pool: MigratedDatabase, database_url: str
) -> None:
    _, capture = _in_thread(PostgresForgeRecordRepository(migrated_pool))
    await capture(_reader(), _clock())
    conn = await asyncpg.connect(database_url)
    try:
        for statement in (
            "UPDATE forge_record SET record = 'x'",
            "DELETE FROM forge_record",
            "TRUNCATE forge_record",
            "UPDATE forge_capture SET manifest = 'x'",
            "DELETE FROM forge_capture",
        ):
            with pytest.raises(asyncpg.PostgresError, match="append-only"):
                await conn.execute(statement)
    finally:
        await conn.close()
