# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The forge capture's ledger store over the in-memory sink, with no server (#443)."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import pytest

from tests.fakes.forge_records import InMemoryForgeRecordSink
from vibey.application.engine.contracts.forge_record_row import ForgeRecordRow
from vibey.infrastructure.engine.repositories.ledger_snapshot_store import LedgerSnapshotStore
from vibey.infrastructure.gh.models.snapshot_store_error import SnapshotStoreError

REPO = "o/r"
AT = "2026-01-01T00:00:00Z"


def _store(sink: InMemoryForgeRecordSink) -> LedgerSnapshotStore:
    return LedgerSnapshotStore(sink, forge="forgejo", repository=REPO, run=asyncio.run)


def test_records_are_sealed_once_and_read_back_from_the_ledger() -> None:
    sink = InMemoryForgeRecordSink()
    seen = [("1", {"title": "one"}), ("2", {"title": "two"})]

    first = _store(sink).append("issue", "issue", AT, seen)
    again = _store(sink).append("issue", "issue", AT, seen)

    assert (first.appended, first.records) == (2, 2)
    assert (again.appended, again.unchanged, again.head) == (0, 2, first.head)
    store = _store(sink)
    assert store.chain("issue").records == 2
    changed = store.append("issue", "issue", AT, [("1", {"title": "edited"})])
    records = list(store.records("issue"))
    assert changed.records == 3 and records[2]["prev"] == records[1]["sha256"]


def test_the_latest_manifest_is_kept_and_read_back() -> None:
    sink = InMemoryForgeRecordSink()
    store = _store(sink)
    assert store.manifest() is None
    manifest: dict[str, Any] = {"captured_at": AT, "schema": "nonsense"}

    path = store.write_manifest(manifest)

    assert path.parts[0] == "forge_capture"
    with pytest.raises(SnapshotStoreError, match="manifest"):
        store.manifest()
    from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot

    good = {"captured_at": AT, "schema": ForgeSnapshot.MANIFEST_SCHEMA}
    store.write_manifest(good)
    assert store.manifest() == good


def test_a_damaged_chain_is_never_read() -> None:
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
        record=json.dumps({}),
    )

    with pytest.raises(SnapshotStoreError, match="forge_record issue position 1"):
        _store(sink).chain("issue")
