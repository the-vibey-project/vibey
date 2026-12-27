# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The writers that stay strict about what they ledger, and the file repositories, with no
server (#443)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from tests.fakes.orm import FakeConnection, FakeOrm, FakeResult
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import make_job
from vibey.application.engine.models.ledger_site_plan import LedgerSitePlan
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.models.media_modality import MediaModality
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.screen_surface import ScreenSurface
from vibey.domain.engine.models.surface_action import SurfaceAction
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.models.wrong_phase import WrongPhase
from vibey.domain.engine.services.visual_inventory import VisualInventory
from vibey.infrastructure.bootstrap.repositories.async_outbox import AsyncOutbox
from vibey.infrastructure.engine.models.ledger_event_draft import LedgerEventDraft
from vibey.infrastructure.engine.models.no_migrations_found import NoMigrationsFound
from vibey.infrastructure.engine.repositories.budget_cap_draft_builder import BudgetCapDraftBuilder
from vibey.infrastructure.engine.repositories.connection_event_appender import (
    ConnectionEventAppender,
)
from vibey.infrastructure.engine.repositories.file_design_spec_repository import (
    FileDesignSpecRepository,
)
from vibey.infrastructure.engine.repositories.file_visual_inventory_repository import (
    FileVisualInventoryRepository,
)
from vibey.infrastructure.engine.repositories.gate_answered_draft_builder import (
    GateAnsweredDraftBuilder,
)
from vibey.infrastructure.engine.repositories.human_gate_repository_support import (
    HumanGateRepositorySupport,
)
from vibey.infrastructure.engine.repositories.job_event_draft_builder import JobEventDraftBuilder
from vibey.infrastructure.engine.repositories.jsonl_shard_store import JsonlShardStore
from vibey.infrastructure.engine.repositories.ledger_repository import LedgerRepository
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.migrator import Migrator
from vibey.infrastructure.engine.repositories.orm_models import OrmModels
from vibey.infrastructure.engine.repositories.phase_transitioned_draft_builder import (
    PhaseTransitionedDraftBuilder,
)
from vibey.infrastructure.engine.services.static_export import StaticExport
from vibey.infrastructure.engine.services.static_site_writer import StaticSiteWriter

AT = datetime(2026, 1, 1, tzinfo=UTC)
PROJECT = UUID("00000000-0000-4000-8000-000000000001")
UNKNOWN = UnrecognizedPhase("from-the-future")


def _draft() -> LedgerEventDraft:
    return LedgerEventDraft(
        project_id=PROJECT,
        cycle=1,
        phase=Phase.BUILD,
        kind=EventKind.WEB_FETCHED,
        engine_id=None,
        job_id=None,
        causation_id=None,
        correlation_id=uuid4(),
        provenance=Provenance.TRUSTED,
        produced_at=AT,
        payload={},
        digest="",
    )


def _event_row(draft: LedgerEventDraft) -> dict[str, object]:
    return {
        "event_id": uuid4(),
        "project_id": draft.project_id,
        "cycle": draft.cycle,
        "phase": draft.phase.value,
        "seq": 1,
        "kind": draft.kind.value,
        "engine_id": None,
        "job_id": None,
        "causation_id": None,
        "correlation_id": draft.correlation_id,
        "provenance": draft.provenance.value,
        "produced_at": draft.produced_at,
        "payload": {},
        "digest": "d",
    }


async def test_an_append_that_cannot_be_read_back_is_an_error() -> None:
    conn = FakeConnection([FakeResult(scalar=4)])

    with pytest.raises(LookupError, match="seq 4"):
        await ConnectionEventAppender().append(conn, _draft())  # type: ignore[arg-type]


class _Connection:
    """An ORM connection that appends at seq 4 and reads back `row`."""

    def __init__(self, row: dict[str, object] | None) -> None:
        self._row = row

    async def scalar(self, statement: object) -> int:
        return 4

    async def execute(self, statement: object) -> SimpleNamespace:
        return SimpleNamespace(mappings=lambda: SimpleNamespace(first=lambda: self._row))


async def test_an_append_returns_the_stored_event_or_refuses() -> None:
    draft = _draft()

    event = await ConnectionEventAppender().append(_Connection(_event_row(draft)), draft)  # type: ignore[arg-type]

    assert event.kind is EventKind.WEB_FETCHED
    with pytest.raises(LookupError, match="seq 4"):
        await ConnectionEventAppender().append(_Connection(None), draft)  # type: ignore[arg-type]


async def test_only_what_this_vibey_knows_is_appended_again() -> None:
    draft = _draft()
    event = await ConnectionEventAppender().append(_Connection(_event_row(draft)), draft)  # type: ignore[arg-type]

    assert LedgerRepository.to_drafts([event])[0].kind is EventKind.WEB_FETCHED
    with pytest.raises(ValueError, match="never writes one"):
        LedgerRepository.to_drafts([replace(event, phase=UNKNOWN)])
    with pytest.raises(ValueError, match="kind"):
        LedgerRepository.to_drafts([replace(event, kind=SimpleNamespace(value="new"))])  # type: ignore[arg-type]


def test_every_job_move_has_its_event() -> None:
    builder, lease = JobEventDraftBuilder(), timedelta(seconds=30)
    job = replace(make_job(PROJECT), lease_expires_at=AT, lease_owner="w")
    gate = uuid4()

    drafts = [
        builder.enqueued(job, depends_on=[gate]),
        builder.claimed(job),
        builder.claimed(job, dispatch_seq=2),
        builder.lease_renewed(job, lease=lease),
        builder.succeeded(job, owner="w"),
        builder.attempt_failed(job, owner="w", error={"why": "x"}),
        builder.deferred(job, owner="w", error={}),
        builder.parked(job, owner=None, reason="r"),
        builder.attempts_granted(job, owner="w"),
        builder.lease_expired(job, expired_owner="w", expired_at=None),
        builder.released(job, gate_id=gate, gate_kind="k", answered_by=None),
        builder.dispatched(job, dispatch_seq=2, not_before=AT, key="k"),
    ]

    assert {draft.job_id for draft in drafts} == {job.id}
    assert [d.payload.get("dispatch_seq") for d in drafts[1:3]] == [None, 2]
    with pytest.raises(ValueError, match="no lease expiry"):
        builder.lease_renewed(replace(job, lease_expires_at=None), lease=lease)
    with pytest.raises(ValueError, match="does not know"):
        builder.claimed(replace(job, phase=UNKNOWN))


def test_nothing_is_recorded_under_an_unknown_phase() -> None:
    project = SimpleNamespace(project_id=PROJECT, phase=UNKNOWN)

    with pytest.raises(WrongPhase):
        BudgetCapDraftBuilder().build(project, None, by="a", account="a", at=AT)  # type: ignore[arg-type]
    with pytest.raises(WrongPhase):
        GateAnsweredDraftBuilder().build(project, None, account=None, at=AT)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="from-the-future"):
        PhaseTransitionedDraftBuilder().build(project, Phase.BUILD, None)  # type: ignore[arg-type]
    with pytest.raises(LookupError, match="a gate"):
        HumanGateRepositorySupport._require(None, context="a gate")


async def test_the_file_repositories_need_a_known_project(tmp_path: Path) -> None:
    projects = InMemoryProjectRepository()
    project = await projects.create("p", tmp_path, max_cycles=1, config={})
    visual = FileVisualInventoryRepository(projects)
    surface = ScreenSurface(
        screen_id="home",
        name="Home",
        action=SurfaceAction.CREATE,
        responsive_states=("narrow",),
        accessibility_requirements=("labels",),
        media_manifest=(MediaManifestEntry("hero", MediaModality.IMAGE, "a hero"),),
    )
    inventory = VisualInventory(surfaces=(surface,))

    assert await visual.load(project.project_id, 1) is None
    await visual.save(project.project_id, 1, inventory)
    assert await visual.load(project.project_id, 1) == inventory
    await visual.publish(project.project_id, 1, inventory)
    assert (tmp_path / ".vibey" / "context" / "visual").is_dir()
    for attempt in (
        visual.load(uuid4(), 1),
        visual.publish(uuid4(), 1, inventory),
        FileDesignSpecRepository(projects).load(uuid4(), 1),
    ):
        with pytest.raises(LookupError, match="unknown project"):
            await attempt
    assert await FileDesignSpecRepository(projects).load(project.project_id, 1) is None


def test_an_empty_migration_directory_is_never_a_migrated_database(tmp_path: Path) -> None:
    with pytest.raises(NoMigrationsFound, match="no migrations found"):
        MigrationCatalog(tmp_path).migrations()
    assert OrmModels._utc_now().tzinfo is UTC


async def test_applying_by_url_goes_to_the_postgres_migrator() -> None:
    with pytest.raises(OSError):
        await Migrator.apply_migrations("postgresql://u:p@127.0.0.1:1/x", (), check_only=True)


async def test_reclaiming_nothing_stale_counts_nothing() -> None:
    async with FakeOrm().transaction() as conn:
        outbox = AsyncOutbox(conn, track_claims=True)  # type: ignore[arg-type]
        assert await outbox.reclaim_stale(timedelta(minutes=1)) == 0


async def test_an_untracked_outbox_never_touches_the_claim_column() -> None:
    orm = FakeOrm(FakeResult(), FakeResult())

    async with orm.transaction() as conn:
        outbox = AsyncOutbox(conn)  # type: ignore[arg-type]
        assert await outbox.claim_batch(5) == []
        await outbox.mark_failed(str(uuid4()), "boom")

    assert not any("claimed_at" in str(s) for s in orm.connection.statements)


def test_the_export_writers_take_the_codec_they_are_given(tmp_path: Path) -> None:
    assert JsonlShardStore(headers=StaticExport.shard_headers())
    StaticSiteWriter(encoder=StaticExport.html_safe_json()).write(
        LedgerSitePlan(shard=None, documents={"a.json": {"n": 1}}),  # type: ignore[arg-type]
        tmp_path,
    )
    assert (tmp_path / "a.json").exists()
