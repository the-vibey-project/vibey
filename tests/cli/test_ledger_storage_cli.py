# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey ledger tiers|archive|verify|restore` over the in-memory app (vibey#114)."""

import asyncio
import dataclasses
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner, Result

from tests.fakes.app import InMemoryApp
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.cli.engine.controllers.main import Main
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.cli.engine.services.interfaces.ledger_storage_command_interface import (
    LedgerStorageCommandInterface,
)
from vibey.cli.engine.services.ledger_storage_command import LedgerStorageCommand
from vibey.cli.engine.services.ledger_storage_support import LedgerStorageSupport
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy
from vibey.domain.engine.services.ledger_segment import LedgerSegment
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.services.in_memory_blob import InMemoryBlob
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec
from vibey.infrastructure.engine.services.ledger_window_sealer import LedgerWindowSealer

runner = CliRunner(env={"_TYPER_FORCE_DISABLE_TERMINAL": "1"})
T0 = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
BUCKET = "vibey-ledger"


class Deployment:
    """An in-memory vibey with, when `durable`, one blob surface that outlives a command."""

    def __init__(self, *, durable: bool = True) -> None:
        self.app = InMemoryApp()
        self.blob = InMemoryBlob()
        self.durable = durable

    @asynccontextmanager
    async def open_app(self) -> AsyncIterator[AppResources]:
        async with self.app.open_app() as resources:
            if self.durable:
                resources = dataclasses.replace(resources, blob=self.blob, blob_durable=True)
            yield resources

    def run(self, *args: str) -> Result:
        composition = CliComposition(open_app=self.open_app)
        return runner.invoke(Main.app, ["ledger", *args], obj=composition)

    def seed(
        self, tmp_path: Path, *, records: int = 5, config: dict[str, object] | None = None
    ) -> UUID:
        async def seeding() -> UUID:
            async with self.open_app() as resources:
                project = await resources.projects.create(
                    f"p-{uuid4().hex[:6]}", tmp_path, max_cycles=5, config=config or {}
                )
                for n in range(records):
                    payload = {"n": n}
                    await resources.ledger.append(
                        LedgerEventDraft(
                            project_id=project.project_id,
                            cycle=1,
                            phase=Phase.BUILD,
                            kind=EventKind.TURN_COMPLETED,
                            engine_id=None,
                            job_id=None,
                            causation_id=None,
                            correlation_id=project.project_id,
                            provenance=Provenance.AGENT,
                            produced_at=T0 + timedelta(seconds=n),
                            payload=payload,
                            digest=Ledger.digest_event(payload),
                        )
                    )
                return project.project_id

        return asyncio.run(seeding())

    def seal(self, project_id: UUID, *windows: tuple[int, int]) -> None:
        async def sealing() -> None:
            async with self.open_app() as resources:
                sealer = LedgerWindowSealer(resources.ledger, resources.ledger_segments)
                for first, last in windows:
                    await sealer.seal(project_id, first_seq=first, last_seq=last)

        asyncio.run(sealing())

    def tamper(self, project_id: UUID, segment: LedgerSegment) -> None:
        """Put a segment in the database behind the sealer's back."""

        async def putting() -> None:
            async with self.open_app() as resources:
                await resources.ledger_segments.put_segment(segment)

        asyncio.run(putting())

    def events(self, project_id: UUID) -> list[str]:
        async def reading() -> list[str]:
            async with self.open_app() as resources:
                events = await resources.ledger.all_for_project(project_id)
                return [LedgerLines.ledger_lines().encode(event) for event in events]

        return asyncio.run(reading())


@pytest.fixture
def sealed(tmp_path: Path) -> tuple[Deployment, UUID]:
    deployment = Deployment()
    pid = deployment.seed(tmp_path)
    deployment.seal(pid, (1, 2), (3, 4))
    return deployment, pid


def test_the_command_is_behind_its_interface() -> None:
    assert isinstance(LedgerStorageSupport.ledger_storage_instance(), LedgerStorageCommandInterface)
    assert isinstance(LedgerStorageCommand(), LedgerStorageCommandInterface)


def test_tiers_reports_what_is_sealed_and_archived(sealed: tuple[Deployment, UUID]) -> None:
    deployment, pid = sealed

    before = deployment.run("tiers", str(pid))
    assert before.exit_code == 0, before.output
    assert "rotation: off" in before.output
    assert "seq 1..5" in before.output
    assert "2 segments through seq 4" in before.output
    assert "1 records not sealed" in before.output
    assert "head names seq 0" in before.output

    assert deployment.run("archive", str(pid)).exit_code == 0
    after = json.loads(deployment.run("tiers", str(pid), "--json").output)
    assert after["archived_through"] == 4 and after["unsealed"] == 1
    assert after["sealed_through"] == 4 and after["stored_bytes"] > 0


def test_tiers_names_the_declared_policy_and_no_archive_without_a_blob_surface(
    tmp_path: Path,
) -> None:
    deployment = Deployment(durable=False)
    deployment.seed(tmp_path, records=0, config={"ledger": {"standard_n": 7}})

    out = deployment.run("tiers")

    assert out.exit_code == 0, out.output
    assert "newest 7 records" in out.output
    assert "not looked at: no blob surface" in out.output


@pytest.mark.parametrize("verb", ["tiers", "archive", "verify"])
def test_an_unknown_project_or_an_empty_deployment_exits_1(verb: str) -> None:
    empty = Deployment()

    assert "no projects found" in empty.run(verb).output
    out = empty.run(verb, str(uuid4()))
    assert out.exit_code == 1 and "unknown project" in out.output


def test_an_in_memory_blob_surface_is_never_an_archive(tmp_path: Path) -> None:
    deployment = Deployment(durable=False)
    pid = deployment.seed(tmp_path)

    for args in (("archive", str(pid)), ("restore", str(pid), "--out", str(tmp_path / "o"))):
        out = deployment.run(*args)
        assert out.exit_code == 1 and "no blob surface is configured" in out.output


def test_archive_stores_once_and_restore_rebuilds_the_records_bit_for_bit(
    sealed: tuple[Deployment, UUID], tmp_path: Path
) -> None:
    deployment, pid = sealed
    rows = deployment.events(pid)

    first = deployment.run("archive", str(pid))
    again = json.loads(deployment.run("archive", str(pid), "--json").output)

    assert "2 newly archived; the archive holds seq 1..4" in first.output
    assert again["written"] == 0 and again["ok"] and again["archived_through"] == 4
    out = tmp_path / "restored.jsonl"
    restored = deployment.run("restore", str(pid), "--out", str(out))
    assert restored.exit_code == 0, restored.output
    assert out.read_text().splitlines() == rows[:4]
    assert out.stat().st_mode & 0o077 == 0
    assert [p.name for p in tmp_path.glob(".restore-*")] == []
    # Nothing left the ledger.
    assert deployment.events(pid) == rows

    refused = deployment.run("restore", str(pid), "--out", str(out))
    assert refused.exit_code == 2 and "never overwrites" in refused.output


def test_restore_needs_no_project_row_and_reads_the_named_bucket(
    sealed: tuple[Deployment, UUID], tmp_path: Path
) -> None:
    deployment, pid = sealed
    deployment.run("archive", str(pid))
    other = Deployment()
    other.blob = deployment.blob

    out = tmp_path / "elsewhere.jsonl"
    result = json.loads(other.run("restore", str(pid), "-o", str(out), "--json").output)

    assert result["ok"] and result["records"] == 4 and result["out"] == str(out)
    missing = other.run("restore", str(pid), "-o", str(tmp_path / "x"), "--bucket", "empty")
    assert missing.exit_code == 1 and "nothing restored from bucket empty" in missing.output
    assert not (tmp_path / "x").exists()


def test_a_damaged_archive_restores_nothing_and_fails_verify(
    sealed: tuple[Deployment, UUID], tmp_path: Path
) -> None:
    deployment, pid = sealed
    deployment.run("archive", str(pid))
    digest = next(key for _, key in deployment.blob.objects if "/data/" in key)
    deployment.blob.objects[(BUCKET, digest)] = b"rot"

    restored = deployment.run("restore", str(pid), "-o", str(tmp_path / "o"), "--json")
    result = json.loads(restored.output)
    verified = deployment.run("verify", str(pid))
    archived = deployment.run("archive", str(pid))

    assert restored.exit_code == 1 and not result["ok"] and result["out"] is None
    assert not (tmp_path / "o").exists()
    assert verified.exit_code == 1 and "stored_bytes" in verified.output
    assert "database (hash walk)" in verified.output and ": ok" in verified.output
    # The damaged object is reported, never replaced.
    assert archived.exit_code == 3 and "never replaced" in archived.output


def test_archive_reports_a_finding_from_reading_back(sealed: tuple[Deployment, UUID]) -> None:
    deployment, pid = sealed
    deployment.run("archive", str(pid))
    # A head further than the entries: what a lost entry looks like.
    deployment.blob.objects[(BUCKET, f"{pid}/head.json")] = b'{"last_seq":9}'

    out = deployment.run("archive", str(pid))

    assert out.exit_code == 1 and "the head names seq 9" in out.output


def test_verify_walks_both_tiers_shallow_and_deep(sealed: tuple[Deployment, UUID]) -> None:
    deployment, pid = sealed
    deployment.run("archive", str(pid))

    shallow = deployment.run("verify", str(pid))
    deep = json.loads(deployment.run("verify", str(pid), "--deep", "--json").output)

    assert shallow.exit_code == 0, shallow.output
    assert "records through seq 5: ok" in shallow.output
    assert "archive (hash walk): seq 1..4: ok" in shallow.output
    assert deep["ok"] and deep["deep"] and deep["archived_through"] == 4


def test_verify_without_a_blob_surface_says_the_archive_was_not_checked(tmp_path: Path) -> None:
    deployment = Deployment(durable=False)
    pid = deployment.seed(tmp_path)

    out = deployment.run("verify", str(pid))

    assert out.exit_code == 0, out.output
    assert "archive: not checked" in out.output


def test_archive_with_nothing_sealed_says_so(tmp_path: Path) -> None:
    deployment = Deployment()
    pid = deployment.seed(tmp_path)

    out = deployment.run("archive", str(pid))

    assert out.exit_code == 0, out.output
    assert "nothing is sealed yet" in out.output


def test_a_broken_chain_is_not_archived(tmp_path: Path) -> None:
    deployment = Deployment()
    pid = deployment.seed(tmp_path)
    # Sealed with no chain link: the walk cannot pass it.
    deployment.seal(pid, (1, 2))

    async def events_of() -> tuple[object, ...]:
        async with deployment.open_app() as resources:
            return await resources.ledger.all_for_project(pid)

    later = asyncio.run(events_of())[2:4]
    deployment.tamper(pid, LedgerSegmentCodec.segment_codec().seal(pid, later))  # type: ignore[arg-type]

    out = deployment.run("archive", str(pid))

    assert out.exit_code == 1 and "no_manifest" in out.output
    assert deployment.blob.objects == {}


def test_deep_verify_finds_a_segment_that_is_not_the_rows(tmp_path: Path) -> None:
    deployment = Deployment()
    pid = deployment.seed(tmp_path)
    other = deployment.seed(tmp_path / "other")

    async def forged() -> LedgerSegment:
        async with deployment.open_app() as resources:
            events = await resources.ledger.all_for_project(other)
        theirs = tuple(dataclasses.replace(e, project_id=pid) for e in events[:2])
        return LedgerSegmentCodec.segment_codec().seal(pid, theirs)

    deployment.tamper(pid, asyncio.run(forged()))

    shallow = deployment.run("verify", str(pid))
    deep = deployment.run("verify", str(pid), "--deep")

    assert shallow.exit_code == 0, shallow.output
    assert deep.exit_code == 1 and "differ from the ledger's rows" in deep.output


def test_deep_verify_reports_a_segment_that_will_not_open(tmp_path: Path) -> None:
    deployment = Deployment()
    pid = deployment.seed(tmp_path)
    deployment.tamper(
        pid,
        LedgerSegment.seal(
            project_id=pid, first_seq=1, last_seq=2, codec="jsonl+zlib", data=b"rot"
        ),
    )

    out = deployment.run("verify", str(pid), "--deep")

    assert out.exit_code == 1 and "invalid ledger segment" in out.output


def test_an_archived_segment_the_database_does_not_hold_is_a_finding(
    sealed: tuple[Deployment, UUID],
) -> None:
    deployment, pid = sealed
    deployment.run("archive", str(pid))
    fresh = Deployment()
    fresh.app, fresh.blob = deployment.app, deployment.blob

    async def forget() -> None:
        async with fresh.open_app() as resources:
            held = resources.ledger_segments._segments  # type: ignore[attr-defined]
            del held[pid][3]

    asyncio.run(forget())
    out = fresh.run("verify", str(pid))

    assert out.exit_code == 1 and "the database holds no segment" in out.output


def test_the_archive_bucket_is_declared_in_the_ledger_table() -> None:
    assert LedgerRotationPolicy.from_config({}).archive_bucket == BUCKET
    declared = {"ledger": {"archive_bucket": "mine"}}
    assert LedgerRotationPolicy.from_config(declared).archive_bucket == "mine"
    for bad in ("  ", 3):
        with pytest.raises(ConfigError):
            LedgerRotationPolicy.from_config({"ledger": {"archive_bucket": bad}})
