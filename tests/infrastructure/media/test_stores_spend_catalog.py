# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The media stores (never following a link), the spend recorder and the catalog."""

import dataclasses
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.media_artifact import MediaArtifact
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.media_config import MediaConfig
from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.repositories.file_media_asset_store import FileMediaAssetStore
from vibey.infrastructure.engine.repositories.file_media_cursor_store import FileMediaCursorStore
from vibey.infrastructure.engine.services.configured_media_catalog import ConfiguredMediaCatalog
from vibey.infrastructure.engine.services.ledger_media_spend_recorder import (
    LedgerMediaSpendRecorder,
)

PROJECT = uuid4()
NOW = datetime.now(UTC)


class _Projects:
    def __init__(self, repo: Path, *, known: bool = True) -> None:
        self._repo, self._known = repo, known

    async def get(self, project_id: UUID) -> ProjectRecord | None:
        if not self._known:
            return None
        return ProjectRecord(
            project_id=project_id,
            name="demo",
            repo_path=self._repo,
            phase=Phase.VISUAL_DESIGN,
            cycle=1,
            max_cycles=3,
            config={},
            created_at=NOW,
            updated_at=NOW,
        )


def _record(asset: str = "home.hero", revision: int = 1) -> MediaAssetRecord:
    return MediaAssetRecord(
        asset, revision, "placeholder", "d" * 64, MediaAssetState.READY, detail="ok"
    )


def _artifact(
    content: bytes = b"<svg/>", asset: str = "home.hero", fmt: str = "svg"
) -> MediaArtifact:
    return MediaArtifact(asset, "placeholder", fmt, content)


async def test_a_record_round_trips_and_a_missing_one_is_none(tmp_path: Path) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    assert await store.load(PROJECT, 1, "home.hero", 1) is None
    await store.save(PROJECT, 1, _record())
    assert await store.load(PROJECT, 1, "home.hero", 1) == _record()
    assert (tmp_path / ".vibey/runs/1/visual/media/home.hero/1.json").is_file()
    await store.save(PROJECT, 1, _record())  # replay overwrites atomically
    assert await store.load(PROJECT, 1, "home.hero", 1) == _record()


async def test_an_unknown_project_is_a_lookup_error(tmp_path: Path) -> None:
    for call in (
        FileMediaAssetStore(_Projects(tmp_path, known=False)).load(PROJECT, 1, "a", 1),
        FileMediaCursorStore(_Projects(tmp_path, known=False)).load(
            PROJECT, 1, MediaModality.IMAGE
        ),
    ):
        with pytest.raises(LookupError):
            await call


@pytest.mark.parametrize("name", ["../x", "a/b", "", ".hidden", "a" * 200, "a..b"])
async def test_an_unsafe_asset_id_never_reaches_the_filesystem(tmp_path: Path, name: str) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    with pytest.raises(ValueError, match="safe file name"):
        await store.load(PROJECT, 1, name, 1)
    assert not (tmp_path / ".vibey").exists()


async def test_the_artifact_is_written_once_and_replayed_identically(tmp_path: Path) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    path = await store.write_artifact(PROJECT, 1, 1, _artifact())
    assert path == ".vibey/context/visual/assets/home.hero/1/home.hero.svg"
    assert (tmp_path / path).read_bytes() == b"<svg/>"
    assert await store.write_artifact(PROJECT, 1, 1, _artifact()) == path


async def test_different_bytes_for_the_same_revision_are_refused(tmp_path: Path) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    await store.write_artifact(PROJECT, 1, 1, _artifact())
    with pytest.raises(FileExistsError, match="new revision"):
        await store.write_artifact(PROJECT, 1, 1, _artifact(b"<svg>2</svg>"))
    assert await store.write_artifact(PROJECT, 1, 2, _artifact(b"<svg>2</svg>"))


@pytest.mark.parametrize("fmt", ["../svg", "s v g", "toolongextension", ""])
async def test_an_output_format_that_is_not_an_extension_is_refused(
    tmp_path: Path, fmt: str
) -> None:
    with pytest.raises(ValueError, match="file extension"):
        await FileMediaAssetStore(_Projects(tmp_path)).write_artifact(
            PROJECT, 1, 1, _artifact(fmt=fmt)
        )


async def test_a_planted_directory_link_is_refused(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    repo = tmp_path / "repo"
    (repo / ".vibey/context").mkdir(parents=True)
    os.symlink(outside, repo / ".vibey/context/visual")
    with pytest.raises(UntrustedPathError):
        await FileMediaAssetStore(_Projects(repo)).write_artifact(PROJECT, 1, 1, _artifact())
    assert list(outside.iterdir()) == []


async def test_a_planted_file_link_is_refused_on_read(tmp_path: Path) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    await store.save(PROJECT, 1, _record())
    target = tmp_path / "secret.json"
    target.write_text("{}")
    record_path = tmp_path / ".vibey/runs/1/visual/media/home.hero/1.json"
    record_path.unlink()
    os.symlink(target, record_path)
    with pytest.raises(UntrustedPathError):
        await store.load(PROJECT, 1, "home.hero", 1)


async def test_a_regular_file_where_a_directory_belongs_is_refused(tmp_path: Path) -> None:
    (tmp_path / ".vibey").write_text("not a directory")
    with pytest.raises(UntrustedPathError):
        await FileMediaAssetStore(_Projects(tmp_path)).save(PROJECT, 1, _record())


async def test_an_unreadable_file_surfaces_its_real_error(tmp_path: Path) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    await store.save(PROJECT, 1, _record())
    record_path = tmp_path / ".vibey/runs/1/visual/media/home.hero/1.json"
    record_path.chmod(0)
    try:
        if os.access(record_path, os.R_OK):  # running as root: nothing to refuse
            pytest.skip("permissions are not enforced for this user")
        with pytest.raises(PermissionError):
            await store.load(PROJECT, 1, "home.hero", 1)
    finally:
        record_path.chmod(0o600)


async def test_a_failed_write_leaves_no_temporary_file(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    store = FileMediaAssetStore(_Projects(tmp_path))
    await store.save(PROJECT, 1, _record())

    def boom(*_args: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError, match="disk full"):
        await store.save(PROJECT, 1, _record(revision=2))
    leftovers = [p.name for p in (tmp_path / ".vibey/runs/1/visual/media/home.hero").iterdir()]
    assert leftovers == ["1.json"]


async def test_cursors_round_trip_per_modality(tmp_path: Path) -> None:
    store = FileMediaCursorStore(_Projects(tmp_path))
    assert await store.load(PROJECT, 1, MediaModality.IMAGE) == {}
    await store.save(PROJECT, 1, MediaModality.IMAGE, {"b": 2, "a": 1})
    assert await store.load(PROJECT, 1, MediaModality.IMAGE) == {"a": 1, "b": 2}
    assert await store.load(PROJECT, 1, MediaModality.AUDIO) == {}


class _Ledger:
    def __init__(self) -> None:
        self.events: list[LedgerEvent] = []

    async def all_for_project(self, project_id: UUID) -> tuple[LedgerEvent, ...]:
        return tuple(self.events)

    async def append(self, draft):  # type: ignore[no-untyped-def]
        event = LedgerEvent(
            event_id=uuid4(),
            project_id=draft.project_id,
            cycle=draft.cycle,
            phase=draft.phase,
            seq=len(self.events) + 1,
            kind=draft.kind,
            engine_id=draft.engine_id,
            job_id=draft.job_id,
            causation_id=draft.causation_id,
            correlation_id=draft.correlation_id,
            provenance=draft.provenance,
            produced_at=draft.produced_at,
            payload=draft.payload,
            digest=draft.digest,
        )
        self.events.append(event)
        return event


async def test_a_reservation_is_counted_once_per_key() -> None:
    ledger = _Ledger()
    recorder = LedgerMediaSpendRecorder(ledger)
    for _ in range(2):
        await recorder.record(
            PROJECT, 1, key="k1", dollars=0.5, asset_id="home.hero", provider_id="paid"
        )
    await recorder.record(PROJECT, 1, key="k2", dollars=0.25, asset_id="a", provider_id="paid")
    assert [e.payload["media_key"] for e in ledger.events] == ["k1", "k2"]
    first = ledger.events[0]
    assert first.kind is EventKind.BUDGET_SPENT and first.phase is Phase.VISUAL_DESIGN
    assert first.payload["dollars"] == 0.5 and first.payload["turns"] == 0


async def test_an_unrelated_budget_event_does_not_suppress_a_reservation() -> None:
    ledger = _Ledger()
    recorder = LedgerMediaSpendRecorder(ledger)
    await recorder.record(PROJECT, 1, key="k1", dollars=1.0, asset_id="a", provider_id="p")
    ledger.events[0] = dataclasses.replace(ledger.events[0], payload={"turns": 1, "dollars": 1.0})
    await recorder.record(PROJECT, 1, key="k1", dollars=1.0, asset_id="a", provider_id="p")
    assert len(ledger.events) == 2


def test_the_catalog_is_the_placeholder_first_then_what_is_declared() -> None:
    catalog = ConfiguredMediaCatalog(transport=object(), environ=lambda name: None)  # type: ignore[arg-type]
    assert [p.descriptor.provider_id for p in catalog.providers_for(MediaConfig())] == [
        "placeholder"
    ]
    config = MediaConfig.from_data(
        {"media": {"providers": {"studio": {"url": "http://127.0.0.1:9000"}}}}
    )
    assert [p.descriptor.provider_id for p in catalog.providers_for(config)] == [
        "placeholder",
        "studio",
    ]
