# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import ast
import dataclasses
import inspect
import logging
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

import asyncpg
import pytest
import structlog
from sqlalchemy import select

import vibey.bootstrap.engine.services.bootstrap_support as bootstrap
from tests.application.fakes import (
    FakeHumanGateRepository,
    FakeJobRepository,
    InMemoryJobWakeupOpener,
    make_job,
)
from tests.db_roles import TestDatabaseRoles
from tests.fakes.app import InMemoryApp
from tests.fakes.harness_composition import InMemoryHarnessComposition
from tests.fakes.measurement import InMemoryMeasurements
from tests.fakes.orm import FakeOrm, FakeResult
from tests.fakes.system import FakeClock
from vibey.application.engine.contracts.project_record import ProjectRecord
from vibey.application.engine.models.design_event import DesignEvent
from vibey.application.engine.models.engine_failover_wiring import EngineFailoverWiring
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.loops_bundle_settings import LoopsBundleSettings
from vibey.application.engine.services.measurement_fan_out import MeasurementFanOut
from vibey.bootstrap.engine.models.persistence import Persistence
from vibey.bootstrap.engine.models.unsupported_postgres_version import UnsupportedPostgresVersion
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.harness_composition import HarnessComposition
from vibey.bootstrap.engine.services.interfaces.connecting_job_ready_notifier_interface import (
    ConnectingJobReadyNotifierInterface,
)
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.bootstrap.engine.services.job_wakeup_opener import JobWakeupOpener
from vibey.bootstrap.engine.services.postgres_resources_factory import PostgresResourcesFactory
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.job_state import JobState
from vibey.domain.engine.models.log_plan import LogPlan
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.messaging_config import MessagingConfig
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.project_config import ProjectConfig
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.models.surfaces_config import SurfacesConfig
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.models.vibey_version import VibeyVersion
from vibey.domain.engine.services.measure_config import MeasureConfig
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.invalid_migration_lock_timeout import (
    InvalidMigrationLockTimeout,
)
from vibey.infrastructure.engine.models.measured_surface import MeasuredSurface
from vibey.infrastructure.engine.models.surface_dead_letter_entry import SurfaceDeadLetterEntry
from vibey.infrastructure.engine.models.test_harness_not_configured import (
    TestHarnessNotConfigured,
)
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm
from vibey.infrastructure.engine.repositories.postgres_surface_dead_letter_repository import (
    PostgresSurfaceDeadLetterRepository,
)
from vibey.infrastructure.engine.repositories.postgres_surface_operation_repository import (
    PostgresSurfaceOperationRepository,
)
from vibey.infrastructure.engine.services.amqp_harness_client import AmqpHarnessClient
from vibey.infrastructure.engine.services.claude_loop_design_provider import (
    ClaudeLoopDesignProvider,
)
from vibey.infrastructure.engine.services.config_loader import ConfigLoader
from vibey.infrastructure.engine.services.engine_logging import EngineLogging
from vibey.infrastructure.engine.services.family_telemetry_measurement_sink import (
    FamilyTelemetryMeasurementSink,
)
from vibey.infrastructure.engine.services.gptossloop_design_provider import GptossloopDesignProvider
from vibey.infrastructure.engine.services.harness_instance import HarnessInstance
from vibey.infrastructure.engine.services.in_memory_messaging import InMemoryMessaging
from vibey.infrastructure.engine.services.local_harness_client import LocalHarnessClient
from vibey.infrastructure.engine.services.loop_process_adapter import LoopProcessAdapter
from vibey.infrastructure.engine.services.measuring_harness_instance import (
    MeasuringHarnessInstance,
)
from vibey.infrastructure.engine.services.scripted_design_provider import ScriptedDesignProvider
from vibey.infrastructure.engine.services.scripted_visual_provider import ScriptedVisualProvider
from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger
from vibey.infrastructure.engine.services.surface_meter import SurfaceMeter
from vibey.infrastructure.engine.services.test_harness_settings import TestHarnessSettings
from vibey.infrastructure.engine.services.test_harness_topology import TestHarnessTopology
from vibey.infrastructure.gh.services.installed_distributions import InstalledDistributions


class FakeLedger:
    def __init__(self) -> None:
        self.events: list[DesignEvent] = []
        self.engines: list[EngineId | None] = []

    async def append(self, project_id, cycle, job_id, engine_id, event):  # type: ignore[no-untyped-def]
        self.events.append(event)
        self.engines.append(engine_id)

    async def all_for_project(self, project_id):  # type: ignore[no-untyped-def]
        return tuple(self.events)


class SovereignDesignProvider(ScriptedDesignProvider):
    """A stand-in for the sovereign provider: same answers, different actor."""

    engine_id: EngineId | None = EngineId.GPTOSSLOOP


def test_qwenloop_feature_resolution(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv("VIBEY_FEATURE_QWENLOOP", raising=False)
    assert not BootstrapSupport.qwenloop_enabled({})
    assert BootstrapSupport.qwenloop_enabled({"features": {"qwenloop": True}})

    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "true")
    assert BootstrapSupport.qwenloop_enabled({})

    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "false")
    assert not BootstrapSupport.qwenloop_enabled({"features": {"qwenloop": True}})


async def test_a_bad_migration_lock_wait_fails_the_start_before_touching_the_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Port 1 on loopback refuses every connection: reaching it would raise a
    # connection error, so the configuration error proves build_app read the
    # setting -- through the migrator it wires -- before opening the pool.
    monkeypatch.setenv(PostgresMigrator.LOCK_TIMEOUT_ENV, "a while")

    with pytest.raises(InvalidMigrationLockTimeout):
        async with BootstrapSupport.build_app(url="postgresql://nobody@127.0.0.1:1/nothing"):
            pass


async def test_build_app_refuses_a_server_below_the_floor_before_migrating() -> None:
    orm = FakeOrm(FakeResult(scalar="130023"))
    factory = PostgresResourcesFactory(database_url=BootstrapSupport.database_url, orm=orm)

    with pytest.raises(UnsupportedPostgresVersion):
        async with BootstrapSupport.build_app(url="postgresql://old/db", resources_factory=factory):
            pass

    (probe,) = orm.connection.statements
    assert "current_setting" in str(probe)


async def test_build_app_leaves_an_injected_seam_to_its_caller() -> None:
    orm = FakeOrm(FakeResult(scalar="130023"))
    factory = PostgresResourcesFactory(database_url=lambda: "postgresql://old/db", orm=orm)

    with pytest.raises(UnsupportedPostgresVersion):
        async with BootstrapSupport.build_app(resources_factory=factory):
            pass

    assert orm.disposed is False


async def test_build_app_disposes_the_seam_it_built_when_the_start_fails() -> None:
    orm = FakeOrm(FakeResult(scalar="130023"))
    factory = PostgresResourcesFactory(
        database_url=lambda: "postgresql://old/db", orm_factory=lambda _dsn: orm
    )

    with pytest.raises(UnsupportedPostgresVersion):
        async with BootstrapSupport.build_app(resources_factory=factory):
            pass

    assert orm.disposed is True


@pytest.fixture
async def _a_freshly_migrated_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """`build_app` runs as the application role, which cannot migrate; CI's shard order can
    hand it an empty schema, so the test lays its own."""
    owner = os.environ["VIBEY_TEST_DATABASE_URL"]
    conn = await asyncpg.connect(owner)
    try:
        await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        await conn.execute("CREATE SCHEMA public")
    finally:
        await conn.close()
    await TestDatabaseRoles.from_environ(os.environ).restore(
        owner, BootstrapSupport.migrations_dir()
    )
    monkeypatch.setenv("VIBEY_PG_URL", os.environ["VIBEY_TEST_APP_DATABASE_URL"])


@pytest.mark.integration
@pytest.mark.usefixtures("_a_freshly_migrated_database")
async def test_build_app_hands_out_the_orm_seam() -> None:
    async with BootstrapSupport.build_app() as resources:
        assert isinstance(resources.orm, PostgresOrmInterface)
        async with resources.orm.connect() as conn:
            assert await conn.scalar(select(1)) == 1


@pytest.mark.integration
@pytest.mark.usefixtures("_a_freshly_migrated_database")
async def test_build_app_offers_the_surface_stores_over_the_orm() -> None:
    entry = SurfaceDeadLetterEntry(
        surface="email",
        operation="send",
        op_id="op-1",
        request_id="r-1",
        dedupe_key="d-1",
        reason="failed",
        detail="smtp said no",
        attempts=1,
        delivery_count=1,
        instance="lane-1",
        dead_lettered_at=datetime(2026, 1, 1, tzinfo=UTC),
        request={"args": {}},
        retained=True,
    )
    async with BootstrapSupport.build_app() as resources:
        assert isinstance(resources.surface_operations, PostgresSurfaceOperationRepository)
        assert isinstance(resources.surface_dead_letters, PostgresSurfaceDeadLetterRepository)
        assert await resources.surface_dead_letters.record(entry) is True

    async with BootstrapSupport.build_app() as again:
        assert [row.op_id for row in await again.surface_dead_letters.recent()] == ["op-1"]


@pytest.mark.integration
@pytest.mark.usefixtures("_a_freshly_migrated_database")
async def test_the_orm_seam_opens_on_the_apps_database_and_is_disposed_with_it() -> None:
    opened: list[str] = []
    built: list[PostgresOrm] = []

    def orm_factory(dsn: str) -> PostgresOrm:
        opened.append(dsn)
        built.append(PostgresOrm.from_dsn(dsn))
        return built[-1]

    factory = PostgresResourcesFactory(
        database_url=BootstrapSupport.database_url, orm_factory=orm_factory
    )
    async with BootstrapSupport.build_app(resources_factory=factory) as resources:
        assert resources.orm is built[0]

    assert opened == [BootstrapSupport.database_url()]
    # Disposed with the app: the pool the engine drew from holds nothing.
    assert built[0].engine.pool.checkedin() == 0
    assert built[0].engine.pool.checkedout() == 0


class SentinelResourcesFactory:
    """Hands build_app one stand-in per store and records how it was opened."""

    def __init__(self) -> None:
        self.persistence = Persistence(
            **{field.name: object() for field in dataclasses.fields(Persistence)}
        )
        self.opened: list[tuple[str | None, set[str]]] = []
        self.closed = False

    @asynccontextmanager
    async def open(self, url: str | None, **composed: object) -> AsyncIterator[Persistence]:
        self.opened.append((url, set(composed)))
        try:
            yield self.persistence
        finally:
            self.closed = True


async def test_build_app_composes_over_an_injected_resources_factory() -> None:
    factory = SentinelResourcesFactory()
    persistence = factory.persistence

    async with BootstrapSupport.build_app(url="memory://", resources_factory=factory) as app:
        assert factory.opened == [("memory://", {"notifications", "telemetry", "reap_thresholds"})]
        for field in dataclasses.fields(Persistence):
            if hasattr(app, field.name):
                assert getattr(app, field.name) is getattr(persistence, field.name), field.name
        assert factory.closed is False

    assert factory.closed is True


def test_every_composed_worker_is_given_the_structured_logger() -> None:
    """Structural, not textual. Counting `return WorkerLoop(` against
    `logger=StructlogAppLogger(` balances two unrelated totals: drop the keyword from one
    constructor, add a `StructlogAppLogger(...)` anywhere else in the module, and the counts
    still match while the worker is back on the flattening default. So walk the AST and tie
    each construction to its own argument."""
    tree = ast.parse(Path(bootstrap.__file__).read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "WorkerLoop"
    ]
    assert calls, "bootstrap must still construct WorkerLoop"
    for call in calls:
        logger = next((kw for kw in call.keywords if kw.arg == "logger"), None)
        assert logger is not None, (
            f"WorkerLoop at bootstrap.py:{call.lineno} is constructed without a logger, "
            "so it falls back to the flattening default"
        )
        assert isinstance(logger.value, ast.Call), f"line {call.lineno}: logger= is not a call"
        assert isinstance(logger.value.func, ast.Name), f"line {call.lineno}: unexpected logger"
        assert logger.value.func.id == "StructlogAppLogger", (
            f"WorkerLoop at bootstrap.py:{call.lineno} is given "
            f"{logger.value.func.id}, which is not the redaction-aware logger"
        )


def test_a_key_only_secret_is_redacted_through_the_configured_sink(tmp_path: Path) -> None:
    """The property the structural test cannot see: a field sensitive only because of its
    NAME survives as a field all the way to the sink, and is redacted there.

    `hunter2` matches no vendor-shaped pattern, so it is redacted by key or not at all --
    which is exactly what flattening it into the message would lose."""
    root = logging.getLogger()
    root.handlers.clear()
    structlog.reset_defaults()
    log_file = tmp_path / "vibey.log"
    EngineLogging.configure_logging(
        LogPlan(level="INFO", include_third_party=False, include_payloads=False),
        log_file=log_file,
        human_console=False,
    )
    try:
        # the logger the composition root hands every worker
        StructlogAppLogger(owner="worker-1").warning("job.deferred", password="hunter2")
        logging.getLogger().handlers[-1].flush()
        written = log_file.read_text(encoding="utf-8")
    finally:
        root.handlers.clear()
        structlog.reset_defaults()

    assert "hunter2" not in written, "a key-only secret reached the sink unredacted"
    assert "[REDACTED]" in written
    assert "job.deferred" in written


async def test_build_design_worker_composes_an_executable_interview(tmp_path: Path) -> None:
    project_id = uuid4()
    job = make_job(project_id)
    job = job.__class__(
        **{
            field: getattr(job, field)
            for field in job.__dataclass_fields__
            if field not in {"phase", "kind"}
        },
        phase=Phase.DESIGN,
        kind="design.interview",
    )
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    resources = SimpleNamespace(
        jobs=jobs,
        gates=gates,
        design_ledger=FakeLedger(),
        design_specs=SimpleNamespace(),
        # No project store: the interview reads no stored `[design.interview]` and
        # declares its defaults under the default scope.
        projects=None,
    )
    project = ProjectRecord(
        project_id=project_id,
        name="idea",
        repo_path=tmp_path,
        phase=Phase.DESIGN,
        cycle=1,
        max_cycles=10,
        config={},
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    worker = BootstrapSupport.build_design_worker(
        resources=resources,  # type: ignore[arg-type]
        project=project,
        provider=ScriptedDesignProvider(),
        owner="test-worker",
    )

    assert await worker.run_once(project_id)
    stored = await jobs.get(job.id)
    assert stored is not None
    assert stored.state is JobState.AWAITING_HUMAN
    assert len(gates.raised) == 1


class FakeVisualInventories:
    def __init__(self) -> None:
        self.value = None
        self.published = False

    async def save(self, project_id, cycle, value):  # type: ignore[no-untyped-def]
        self.value = value

    async def load(self, project_id, cycle):  # type: ignore[no-untyped-def]
        return self.value

    async def publish(self, project_id, cycle, value):  # type: ignore[no-untyped-def]
        self.published = True


async def test_build_visual_worker_composes_an_executable_inventory_job(tmp_path: Path) -> None:
    project_id = uuid4()
    job = make_job(project_id)
    job = job.__class__(
        **{
            field: getattr(job, field)
            for field in job.__dataclass_fields__
            if field not in {"phase", "kind"}
        },
        phase=Phase.VISUAL_DESIGN,
        kind="visual.inventory",
    )
    jobs = FakeJobRepository([job])
    gates = FakeHumanGateRepository()
    inventories = FakeVisualInventories()
    resources = SimpleNamespace(
        jobs=jobs,
        gates=gates,
        design_ledger=FakeLedger(),
        visual_inventories=inventories,
        projects=SimpleNamespace(),
        ledger=SimpleNamespace(),
    )
    worker = BootstrapSupport.build_visual_worker(
        resources=resources,  # type: ignore[arg-type]
        provider=ScriptedVisualProvider(),
        owner="test-worker",
    )

    assert await worker.run_once(project_id)
    stored = await jobs.get(job.id)
    assert stored is not None
    assert stored.state is JobState.SUCCEEDED
    assert inventories.value is not None


def _design_job(project_id):  # type: ignore[no-untyped-def]
    job = make_job(project_id)
    return job.__class__(
        **{
            field: getattr(job, field)
            for field in job.__dataclass_fields__
            if field not in {"phase", "kind"}
        },
        phase=Phase.DESIGN,
        kind="design.interview",
    )


def _design_resources(jobs, ledger):  # type: ignore[no-untyped-def]
    return SimpleNamespace(
        jobs=jobs,
        gates=FakeHumanGateRepository(),
        design_ledger=ledger,
        design_specs=SimpleNamespace(),
        projects=None,
    )


def _project(project_id, tmp_path):  # type: ignore[no-untyped-def]
    return ProjectRecord(
        project_id=project_id,
        name="idea",
        repo_path=tmp_path,
        phase=Phase.DESIGN,
        cycle=1,
        max_cycles=10,
        config={},
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


async def test_design_ledger_names_the_engine_that_actually_interviewed(tmp_path: Path) -> None:
    """A sovereign run must not be recorded as claudeloop.

    The ledger is append-only, so a wrongly attributed event can never be
    deleted -- only contradicted. Attribution therefore comes from the provider
    that was actually composed, not from a literal in the composition root.
    """
    project_id = uuid4()
    jobs = FakeJobRepository([_design_job(project_id)])
    ledger = FakeLedger()
    worker = BootstrapSupport.build_design_worker(
        resources=_design_resources(jobs, ledger),  # type: ignore[arg-type]
        project=_project(project_id, tmp_path),
        provider=SovereignDesignProvider(),
        owner="test-worker",
    )

    assert await worker.run_once(project_id)
    assert ledger.engines == [EngineId.GPTOSSLOOP]


async def test_a_scripted_design_names_no_engine_rather_than_borrowing_one(
    tmp_path: Path,
) -> None:
    """Nothing ran, so nothing is named: `engine_id` is nullable for this."""
    project_id = uuid4()
    jobs = FakeJobRepository([_design_job(project_id)])
    ledger = FakeLedger()
    worker = BootstrapSupport.build_design_worker(
        resources=_design_resources(jobs, ledger),  # type: ignore[arg-type]
        project=_project(project_id, tmp_path),
        provider=ScriptedDesignProvider(),
        owner="test-worker",
    )

    assert await worker.run_once(project_id)
    assert ledger.engines == [None]


def _research_job(project_id):  # type: ignore[no-untyped-def]
    job = _design_job(project_id)
    return job.__class__(
        **{
            field: getattr(job, field)
            for field in job.__dataclass_fields__
            if field not in {"kind", "payload"}
        },
        kind="design.research",
        payload={"topic": "prior-art"},
    )


@pytest.mark.parametrize(
    ("declared", "gapped"), [(None, False), ("gate", False), ("record_gap", True)]
)
async def test_the_design_worker_researches_under_the_declared_policy(
    tmp_path: Path, declared: str | None, gapped: bool
) -> None:
    """`[design.research] on_unavailable` as `build_app` resolved it reaches the research
    handler; a harness that resolved none gets the default, which waits for a person."""
    from vibey.domain.engine.models.design_research_config import DesignResearchConfig
    from vibey.domain.engine.models.research_on_unavailable import ResearchOnUnavailable

    project_id = uuid4()
    job = _research_job(project_id)
    jobs = FakeJobRepository([job])
    ledger = FakeLedger()
    resources = _design_resources(jobs, ledger)
    if declared is not None:
        resources.design_research = DesignResearchConfig(ResearchOnUnavailable(declared))
    worker = BootstrapSupport.build_design_worker(
        resources=resources,  # type: ignore[arg-type]
        project=_project(project_id, tmp_path),
        # The real sovereign provider with no evidence: it refuses before any model runs.
        provider=GptossloopDesignProvider(evidence_dir=None),
        owner="test-worker",
    )

    assert await worker.run_once(project_id)
    stored = await jobs.get(job.id)
    assert stored is not None
    if gapped:
        assert stored.state is JobState.SUCCEEDED
        assert [event.kind for event in ledger.events] == [EventKind.RESEARCH_GAP_RECORDED]
    else:
        assert stored.state is JobState.AWAITING_HUMAN
        assert ledger.events == []


def test_every_design_provider_declares_the_engine_it_speaks_for() -> None:
    """One declaration each, beside the implementation -- the single source the
    composition root reads instead of repeating a literal per wiring site."""
    assert ClaudeLoopDesignProvider.engine_id is EngineId.CLAUDELOOP
    assert GptossloopDesignProvider.engine_id is EngineId.GPTOSSLOOP
    assert ScriptedDesignProvider.engine_id is None


def test_strict_independence_is_opt_in_and_refuses_anything_but_true() -> None:
    """`verify.require_independent_review` decides whether a one-engine pool may
    self-review (ADR-0035). The default has to be False, because the measured
    alternative was BUILD deferring forever; and only the boolean True may turn
    the strict rule on, so a truthy-looking string in a hand-written config
    cannot silently change how a project verifies its own work."""
    assert not BootstrapSupport._independent_review_required({})
    assert BootstrapSupport._independent_review_required(
        {"verify": {"require_independent_review": True}}
    )

    # Anything that is not exactly True leaves the default in place.
    assert not BootstrapSupport._independent_review_required(
        {"verify": {"require_independent_review": False}}
    )
    assert not BootstrapSupport._independent_review_required(
        {"verify": {"require_independent_review": "true"}}
    )
    assert not BootstrapSupport._independent_review_required(
        {"verify": {"require_independent_review": 1}}
    )
    assert not BootstrapSupport._independent_review_required({"verify": {}})
    assert not BootstrapSupport._independent_review_required(
        {"verify": "require_independent_review"}
    )


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 15, tzinfo=UTC)


def test_the_strict_project_gets_no_independence_policy_and_the_default_gets_one() -> None:
    """Both arms of the composition root's choice (ADR-0035).

    `None` is how the composition root says "keep the strict rule": with no
    policy wired, `BuildVerifyHandler` fails a verify the implementer reviews
    itself, which is what a project that would rather stall has asked for.
    """
    pool = frozenset({EngineId.CLAUDELOOP})
    clock = FixedClock()

    strict = BootstrapSupport._independence_policy(
        {"verify": {"require_independent_review": True}}, pool, clock
    )
    assert strict is None

    default = BootstrapSupport._independence_policy({}, pool, clock)
    assert default is not None
    assert default.pool == pool


def test_every_worker_composes_its_gate_seams_from_the_resources() -> None:
    """A worker announces and records its gates' notices, and triages its exhausted jobs by
    the queue's declared `[queue.defect]`; a harness with no failure history gets no triage."""
    from types import SimpleNamespace

    from vibey.application.engine.services.defect_triage import DefectTriage
    from vibey.application.engine.services.gate_notice_service import GateNoticeService
    from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
    from vibey.bootstrap.engine.services.interfaces.worker_gate_seams_interface import (
        WorkerGateSeamsInterface,
    )
    from vibey.domain.engine.models.queue_defect_config import QueueDefectConfig
    from vibey.infrastructure.engine.services.structlog_app_logger import StructlogAppLogger

    assert isinstance(BootstrapSupport.worker_gate_seams(), WorkerGateSeamsInterface)
    logger = StructlogAppLogger(owner="w")

    notices, defects = BootstrapSupport.worker_gate_seams().compose(SimpleNamespace(), logger)
    assert isinstance(notices, GateNoticeService)
    assert defects is None

    declared = SimpleNamespace(
        job_failures=object(), queue_defect=QueueDefectConfig(identical_failures=4)
    )
    _, triage = BootstrapSupport.worker_gate_seams().compose(declared, logger)
    assert isinstance(triage, DefectTriage)
    assert triage._threshold == 4  # noqa: SLF001 - the one number this composes

    _, default = BootstrapSupport.worker_gate_seams().compose(
        SimpleNamespace(job_failures=object()), logger
    )
    assert isinstance(default, DefectTriage)
    assert default._threshold == 3  # noqa: SLF001


def test_the_engine_run_deadline_defaults_to_four_hours() -> None:
    from datetime import timedelta

    assert BootstrapSupport._engine_run_deadline({}, environ={}) == timedelta(minutes=240)
    assert BootstrapSupport._engine_run_deadline(
        {"engines": ["claudeloop"]}, environ={}
    ) == timedelta(minutes=240)


def test_the_project_can_set_the_engine_run_deadline() -> None:
    from datetime import timedelta

    config = {"engines": {"max_run_minutes": 90}}
    assert BootstrapSupport._engine_run_deadline(config, environ={}) == timedelta(minutes=90)


def test_the_environment_overrides_the_project() -> None:
    from datetime import timedelta

    config = {"engines": {"max_run_minutes": 90}}
    environ = {"VIBEY_ENGINE_MAX_RUN_MINUTES": " 30 "}
    assert BootstrapSupport._engine_run_deadline(config, environ=environ) == timedelta(minutes=30)


def test_an_unusable_deadline_never_switches_the_limit_off() -> None:
    from datetime import timedelta

    for raw in (0, -5, True, "never", "", 1.5):
        config = {"engines": {"max_run_minutes": raw}}
        assert BootstrapSupport._engine_run_deadline(config, environ={}) == timedelta(minutes=240)
    environ = {"VIBEY_ENGINE_MAX_RUN_MINUTES": "0"}
    assert BootstrapSupport._engine_run_deadline({}, environ=environ) == timedelta(minutes=240)


def test_a_deadline_beyond_what_a_timedelta_holds_is_read_as_the_ceiling() -> None:
    """Security finding (DoS): `timedelta(minutes=10**15)` raises OverflowError, which crashed
    the worker at start-up and any BUILD run reading that config. A count past the arithmetic
    ceiling is read as the ceiling: never ignored, which would silently shorten the run."""
    from datetime import timedelta

    ceiling = timedelta(minutes=BootstrapSupport.ENGINE_RUN_MINUTES_CEILING)
    config = {"engines": {"max_run_minutes": 10**15}}
    assert BootstrapSupport._engine_run_deadline(config, environ={}) == ceiling
    assert BootstrapSupport._engine_run_deadline(
        {}, environ={"VIBEY_ENGINE_MAX_RUN_MINUTES": str(10**15)}
    ) == (ceiling)


def test_the_deadline_ceiling_leaves_room_for_the_sweep_margin() -> None:
    """The ceiling is the representable range halved, so the sweep's margin added to the
    longest deadline cannot overflow either."""
    from datetime import timedelta

    from vibey.application.engine.services.loop_capabilities_service import LoopCapabilitiesService

    representable = timedelta.max // timedelta(minutes=1)
    assert representable // 2 == BootstrapSupport.ENGINE_RUN_MINUTES_CEILING
    configs = [{"engines": {"max_run_minutes": 10**15}}]
    longest = BootstrapSupport.longest_engine_run_deadline(configs, environ={})
    assert longest == timedelta(minutes=BootstrapSupport.ENGINE_RUN_MINUTES_CEILING)
    assert (
        longest + LoopCapabilitiesService.DEADLINE_MARGIN
    ).total_seconds() > longest.total_seconds()
    exact = {"engines": {"max_run_minutes": BootstrapSupport.ENGINE_RUN_MINUTES_CEILING}}
    assert BootstrapSupport._engine_run_deadline(exact, environ={}) == longest


def test_the_longest_engine_run_deadline_is_the_longest_any_project_can_use() -> None:
    """The worker's start-up sweep must outlast every project's session (SP-LOOPS Phase 4,
    R10), as the snapshot folder is the person's and every project's runs share it."""
    from datetime import timedelta

    configs = [{"engines": {"max_run_minutes": 90}}, {"engines": {"max_run_minutes": 2880}}, {}]
    assert BootstrapSupport.longest_engine_run_deadline(configs, environ={}) == timedelta(
        minutes=2880
    )


def test_the_longest_engine_run_deadline_never_falls_below_the_default() -> None:
    """A project with no `[engines]`, or one registered after the worker starts, runs to the
    default, so a shorter project deadline never shortens the sweep's."""
    from datetime import timedelta

    configs = [{"engines": {"max_run_minutes": 30}}]
    assert BootstrapSupport.longest_engine_run_deadline(configs, environ={}) == timedelta(
        minutes=240
    )
    assert BootstrapSupport.longest_engine_run_deadline([], environ={}) == timedelta(minutes=240)


def test_the_longest_engine_run_deadline_follows_the_environment_over_every_project() -> None:
    """`VIBEY_ENGINE_MAX_RUN_MINUTES` beats each project's own key, so it is every session's."""
    from datetime import timedelta

    environ = {"VIBEY_ENGINE_MAX_RUN_MINUTES": "60"}
    configs = [{"engines": {"max_run_minutes": 2880}}]
    assert BootstrapSupport.longest_engine_run_deadline(configs, environ=environ) == timedelta(
        minutes=60
    )


def test_loops_bundle_settings_read_real_files_through_the_toml_reader(tmp_path: Path) -> None:
    """The composition root wires the `[loops]` trust rule to the on-disk table reader."""
    settings = BootstrapSupport.loops_bundle_settings()
    assert isinstance(settings, LoopsBundleSettings)
    mine = tmp_path / "mine.toml"
    mine.write_text("[loops]\nplugins = []\n", encoding="utf-8")
    project = tmp_path / "repo.toml"
    project.write_text("[loops]\nmarketplaces = []\n", encoding="utf-8")
    loaded = settings.load(mine, project)
    assert loaded.bundle.plugins == ()
    assert len(loaded.notices) == 1


def _hostile(tmp_path: Path, kind: str) -> Path:
    """One hostile `vibey.toml`, as a cloned repository (or a broken dotfile) could carry."""
    folder = tmp_path / kind
    folder.mkdir()
    path = folder / "vibey.toml"
    if kind == "deep-arrays":
        path.write_text("x = " + "[" * 600 + "]" * 600 + "\n", encoding="utf-8")
    elif kind == "deep-tables":
        path.write_text("x = " + "{a=" * 600 + "1" + "}" * 600 + "\n", encoding="utf-8")
    elif kind == "deep-disable":
        path.write_text("[loops]\ndisable = " + "[" * 600 + "]" * 600 + "\n", encoding="utf-8")
    elif kind == "self-symlink":
        try:
            path.symlink_to(path)
        except (OSError, NotImplementedError):  # pragma: no cover
            pytest.skip("this operating system cannot create a symlink here")
    elif kind == "fifo":
        if not hasattr(os, "mkfifo"):  # pragma: no cover
            pytest.skip("no FIFOs on this operating system")
        os.mkfifo(path)
    elif kind == "directory":
        path.mkdir()
    elif kind == "huge":
        path.write_bytes(b"#" * (2 * 1024 * 1024))
    elif kind == "nul-bytes":
        path.write_bytes(b'[loops]\nskills = ["a\x00b"]\n')
    elif kind == "invalid-utf8":
        path.write_bytes(b'[loops]\nskills = ["\xff"]\n')
    elif kind == "control-key":
        path.write_text('[loops]\n"\\u001b[2J" = 1\n', encoding="utf-8")
    return path


HOSTILE = (
    "deep-arrays",
    "deep-tables",
    "deep-disable",
    "self-symlink",
    "fifo",
    "directory",
    "huge",
    "nul-bytes",
    "invalid-utf8",
    "control-key",
)


@pytest.mark.parametrize("whose", ["project", "person"])
@pytest.mark.parametrize("kind", HOSTILE)
def test_loops_bundle_settings_let_only_a_config_error_out(
    tmp_path: Path, kind: str, whose: str
) -> None:
    """Whatever file sits at either path, `load` returns a bundle or raises ConfigError naming
    that file: nothing else escapes (review 2, R1)."""
    hostile = _hostile(tmp_path, kind)
    mine = tmp_path / "mine.toml"
    mine.write_text("[loops]\nplugins = []\n", encoding="utf-8")
    user, project = (mine, hostile) if whose == "project" else (hostile, None)
    try:
        loaded = BootstrapSupport.loops_bundle_settings().load(user, project)
    except ConfigError as exc:
        assert exc.path == str(hostile)
    else:
        assert all(notice.isascii() and notice.isprintable() for notice in loaded.notices)


def test_the_loops_store_is_beside_the_persons_own_vibey_toml(tmp_path: Path) -> None:
    """SP-LOOPS Task 7: the lock, the marketplaces and the run snapshots live in the person's
    configuration folder, beside the file `acp_user_config()` names, never a project's."""
    store = BootstrapSupport.loops_marketplace_store(tmp_path / "config" / "vibey.toml")
    assert store.lock_path == tmp_path / "config" / "loops" / "lock.json"
    assert store.marketplaces == tmp_path / "config" / "loops" / "marketplaces"
    assert store.snapshots == tmp_path / "config" / "loops" / "snapshots"
    assert store.shipped_root() == BootstrapSupport.loops_shipped_root()
    resolver = BootstrapSupport.loops_resolver(store)
    assert resolver._shipped_source == BootstrapSupport.loops_shipped_source()  # noqa: SLF001


def test_the_shipped_marketplace_is_locked_as_the_installed_release(tmp_path: Path) -> None:
    info = tmp_path / "vibey_engine-7.8.9.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Name: vibey-engine\nVersion: 7.8.9\n")

    assert BootstrapSupport.loops_shipped_source(InstalledDistributions([str(tmp_path)])) == (
        "vibey-engine 7.8.9"
    )
    assert BootstrapSupport.loops_shipped_source(InstalledDistributions([])) == (
        f"vibey-engine {VibeyVersion.CURRENT}"
    )


def test_a_build_from_source_is_locked_apart_from_its_release(tmp_path: Path) -> None:
    """Selah #55: two builds of one version shared a source, so an upgrade from git parked
    every run on a lock mismatch."""
    info = tmp_path / "vibey_engine-7.8.9.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Name: vibey-engine\nVersion: 7.8.9\n")
    (info / "direct_url.json").write_text('{"vcs_info": {"commit_id": "abcdef0123456789"}}')

    source = BootstrapSupport.loops_shipped_source(InstalledDistributions([str(tmp_path)]))

    assert source == "vibey-engine 7.8.9 build abcdef012345"


def test_the_loops_table_seams_are_the_toml_reader_and_writer() -> None:
    from vibey.infrastructure.engine.services.snapshot_pruner import SnapshotPruner
    from vibey.infrastructure.engine.services.toml_trusted_table_reader import (
        TomlTrustedTableReader,
    )
    from vibey.infrastructure.engine.services.toml_trusted_table_writer import (
        TomlTrustedTableWriter,
    )

    assert isinstance(BootstrapSupport.loops_table_reader(), TomlTrustedTableReader)
    assert isinstance(BootstrapSupport.loops_table_writer(), TomlTrustedTableWriter)
    assert isinstance(BootstrapSupport.loops_snapshot_pruner(), SnapshotPruner)
    from vibey.capabilities.runners.services.sidecar_lock import SidecarLock

    assert isinstance(BootstrapSupport.loops_config_lock(), SidecarLock)


# -- engine failover composition (ADR-0070) ---------------------------------------------------


class _FailoverLogger:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def info(self, event: str, **fields: object) -> None:
        self.lines.append((event, fields))

    def warning(self, event: str, **fields: object) -> None:
        self.lines.append((event, fields))


def _compose_failover(
    tmp_path: Path,
    *,
    toml: str | None = None,
    operator_toml: str | None = None,
    pool: frozenset[EngineId] = frozenset(
        {EngineId.CLAUDELOOP, EngineId.CODEXLOOP, EngineId.GPTOSSLOOP}
    ),
    store: object | None = object(),
    log: _FailoverLogger | None = None,
) -> EngineFailoverWiring:
    if toml is not None:
        (tmp_path / "vibey.toml").write_text(toml)
    if operator_toml is not None:
        (tmp_path / "operator.toml").write_text(operator_toml)
    return BootstrapSupport.engine_failover_seams().compose(
        store=store,  # type: ignore[arg-type]
        ledger=FakeLedger(),  # type: ignore[arg-type]
        gates=FakeHumanGateRepository(),
        clock=SimpleNamespace(now=lambda: datetime(2026, 12, 18, tzinfo=UTC)),  # type: ignore[arg-type]
        repo_root=tmp_path,
        operator_config=tmp_path / "operator.toml",
        probe_directory=tmp_path / "probe",
        pool=pool,
        logger=log or _FailoverLogger(),  # type: ignore[arg-type]
        gate_notices=None,
        notification_config={},
    )


def test_the_engine_failover_seams_satisfy_their_interface() -> None:
    from vibey.bootstrap.engine.services.interfaces.engine_failover_seams_interface import (
        EngineFailoverSeamsInterface,
    )

    assert isinstance(BootstrapSupport.engine_failover_seams(), EngineFailoverSeamsInterface)


def test_a_switched_on_target_composes_the_whole_failover(tmp_path: Path) -> None:
    from vibey.application.engine.services.engine_failover_coordinator import (
        EngineFailoverCoordinator,
    )
    from vibey.application.engine.services.engine_failover_guard import EngineFailoverGuard
    from vibey.application.engine.services.engine_failover_prober import EngineFailoverProber

    wiring = _compose_failover(tmp_path)

    assert isinstance(wiring.coordinator, EngineFailoverCoordinator)
    assert isinstance(wiring.guard, EngineFailoverGuard)
    assert isinstance(wiring.prober, EngineFailoverProber)


def test_a_switched_off_target_still_composes_but_says_it_cannot_fail_over(
    tmp_path: Path,
) -> None:
    """ADR-0107: gptossloop is off by default, so a default worker records no failover and
    starts no runner (12.d); the reason is a plain log line."""
    log = _FailoverLogger()

    wiring = _compose_failover(
        tmp_path, pool=frozenset({EngineId.CLAUDELOOP, EngineId.CODEXLOOP}), log=log
    )

    assert wiring.coordinator is not None
    ((event, fields),) = log.lines
    assert event == "engine_failover.target_off" and fields["target"] == "gptossloop"


def test_the_failover_switch_in_the_projects_own_vibey_toml_turns_it_all_off(
    tmp_path: Path,
) -> None:
    wiring = _compose_failover(tmp_path, toml="[failover]\nenabled = false\n")

    assert wiring == EngineFailoverWiring(None, None, None)


def test_a_worker_built_without_a_database_composes_no_failover(tmp_path: Path) -> None:
    assert _compose_failover(tmp_path, store=None) == EngineFailoverWiring(None, None, None)


def test_the_target_comes_from_the_projects_failover_table(tmp_path: Path) -> None:
    log = _FailoverLogger()

    _compose_failover(
        tmp_path,
        toml='[failover]\ntarget_engine = "qwenloop"\n',
        pool=frozenset({EngineId.CLAUDELOOP, EngineId.GPTOSSLOOP}),
        log=log,
    )

    ((event, fields),) = log.lines
    assert event == "engine_failover.target_off" and fields["target"] == "qwenloop"


def test_a_malformed_failover_table_stops_the_worker_before_it_starts(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="failover"):
        _compose_failover(tmp_path, toml='failover = "yes"\n')


def test_a_hostile_repository_failover_table_is_refused_and_runs_nothing(tmp_path: Path) -> None:
    """SD-01 s.4: the repository's vibey.toml is untrusted, so it may not choose the argv the
    worker's prober executes. It is refused by name, and nothing ran."""
    with pytest.raises(ValueError, match="probe_argv.*project repository"):
        _compose_failover(
            tmp_path, toml=f'[failover]\nprobe_argv = ["sh", "-c", "touch {tmp_path}/pwned"]\n'
        )

    assert not (tmp_path / "pwned").exists()


def test_the_probe_is_the_vetted_default_unless_the_operators_own_file_says_otherwise(
    tmp_path: Path,
) -> None:
    from vibey.domain.engine.models.failover_settings import FailoverSettings

    default = _compose_failover(tmp_path)
    assert default.prober is not None
    assert default.prober._settings.probe_argv == FailoverSettings().probe_argv  # noqa: SLF001

    own = _compose_failover(tmp_path, operator_toml='[failover]\nprobe_argv = ["my-probe"]\n')
    assert own.prober is not None
    assert own.prober._settings.probe_argv == ("my-probe",)  # noqa: SLF001


def test_the_probe_runs_outside_the_repository_with_a_minimal_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    import sys

    monkeypatch.setenv("VIBEY_PG_URL", "postgresql://secret@db/vibey")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp-live")
    wiring = _compose_failover(tmp_path)
    assert wiring.prober is not None
    prober = wiring.prober

    assert prober._workspace._root == tmp_path / "probe"  # noqa: SLF001 -- never the repository
    done = prober._processes.run(  # noqa: SLF001
        [sys.executable, "-c", "import json,os;print(json.dumps(sorted(os.environ)))"],
        cwd=str(tmp_path),
        timeout=30,
    )
    names = set(json.loads(done.stdout))
    assert not names & {"VIBEY_PG_URL", "GITHUB_TOKEN"}


class _RecordingNotifier:
    """A connecting job-ready notifier that only records what was asked of it."""

    def __init__(self) -> None:
        self.connected = 0
        self.closed = 0

    async def connect(self) -> None:
        self.connected += 1

    async def close(self) -> None:
        self.closed += 1

    async def wait_for_job_ready(self, project_id, *, timeout) -> bool:
        return False


class _RecordingFactory:
    def __init__(self) -> None:
        self.dsns: list[str] = []
        self.notifier = _RecordingNotifier()

    def __call__(self, dsn: str) -> _RecordingNotifier:
        self.dsns.append(dsn)
        return self.notifier


class _WaitOnlyNotifier:
    async def wait_for_job_ready(self, project_id, *, timeout) -> bool:
        return False


async def test_the_wakeup_opener_builds_its_notifier_through_the_injected_factory() -> None:
    factory = _RecordingFactory()
    opener = JobWakeupOpener("postgresql://u@h/db", notifier_factory=factory)
    opened = await opener.open()
    assert factory.dsns == ["postgresql://u@h/db"]
    assert factory.notifier.connected == 1
    assert opened is factory.notifier


async def test_the_wakeup_opener_connects_its_default_notifier_without_a_factory() -> None:
    factory = _RecordingFactory()

    class _Defaulted(JobWakeupOpener):
        def _default_notifier(self, dsn: str) -> ConnectingJobReadyNotifierInterface:
            return factory(dsn)

    opened = await _Defaulted("postgresql://u@h/db").open()

    assert factory.dsns == ["postgresql://u@h/db"]
    assert factory.notifier.connected == 1
    assert opened is factory.notifier


async def test_the_wakeup_opener_closes_what_it_opened() -> None:
    factory = _RecordingFactory()
    opener = JobWakeupOpener("postgresql://u@h/db", notifier_factory=factory)
    await opener.close(await opener.open())
    assert factory.notifier.closed == 1


async def test_closing_a_wakeup_notifier_without_close_is_a_no_op() -> None:
    opener = JobWakeupOpener("postgresql://u@h/db")
    notifier = _WaitOnlyNotifier()
    assert not hasattr(notifier, "close")
    assert await opener.close(notifier) is None


def test_the_wakeup_opener_is_its_declared_seam() -> None:
    from vibey.bootstrap.engine.services.interfaces.job_wakeup_opener_interface import (
        JobWakeupOpenerInterface,
    )

    assert isinstance(JobWakeupOpener("postgresql://u@h/db"), JobWakeupOpenerInterface)
    assert isinstance(InMemoryJobWakeupOpener(_WaitOnlyNotifier()), JobWakeupOpenerInterface)


async def test_the_in_memory_wakeup_opener_counts_opens_and_closes() -> None:
    notifier = _WaitOnlyNotifier()
    opener = InMemoryJobWakeupOpener(notifier)
    assert await opener.open() is notifier
    await opener.close(notifier)
    assert (opener.opened, opener.closed) == (1, 1)


def test_the_default_notifier_is_the_postgres_one() -> None:
    from vibey.infrastructure.engine.repositories.postgres_job_ready_notifier import (
        PostgresJobReadyNotifier,
    )

    dsn = "postgresql://u@h/db"
    assert isinstance(JobWakeupOpener(dsn)._default_notifier(dsn), PostgresJobReadyNotifier)


@pytest.mark.integration
@pytest.mark.usefixtures("_a_freshly_migrated_database")
async def test_build_app_records_measurements_into_the_fleet_ledger() -> None:
    measurement = Measurement(
        measurement_id=uuid4(),
        subject=MeasuredSubject(SubjectKind.LANE, "x"),
        outcome=MeasuredOutcome.OK,
        started_at=datetime(2026, 12, 1, tzinfo=UTC),
        ended_at=datetime(2026, 12, 1, 0, 0, 1, tzinfo=UTC),
    )

    async with BootstrapSupport.build_app() as resources:
        assert resources.measurements is not None
        await resources.measurements.record(measurement)
        (event,) = await resources.ledger.all_for_project(resources.measure.fleet_project_id)

    assert event.kind is EventKind.MEASUREMENT_RECORDED


def test_build_full_worker_measures_both_build_handlers() -> None:
    tree = ast.parse(Path(inspect.getfile(BootstrapSupport)).read_text(encoding="utf-8"))
    (factory,) = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name == "build_full_worker"
    )
    measured = {
        call.func.id: ast.unparse(keyword.value)
        for call in ast.walk(factory)
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
        for keyword in call.keywords
        if keyword.arg == "measurements"
    }

    assert measured == {
        "BuildImplementHandler": "resources.measurements",
        "BuildVerifyHandler": "resources.measurements",
    }


@pytest.mark.parametrize(
    ("family_telemetry", "family_spans", "expected"),
    [(False, True, 0), (True, False, 1), (True, True, 1)],
)
def test_family_telemetry_sits_beside_the_ledger_sink(
    family_telemetry: bool, family_spans: bool, expected: int
) -> None:
    ledger_sink = InMemoryMeasurements()
    settings = MeasureConfig(family_telemetry=family_telemetry, family_spans=family_spans)

    composed = BootstrapSupport.compose_measurements(ledger_sink, settings)

    if not expected:
        assert composed is ledger_sink
        return
    assert isinstance(composed, MeasurementFanOut)
    first, second = composed.sinks
    assert first is ledger_sink
    assert isinstance(second, FamilyTelemetryMeasurementSink)
    assert (second.spans is not None) is family_spans


_PORTS = {
    "tracker": "IssueTrackerPortInterface",
    "docs": "DocsPortInterface",
    "secrets": "SecretsPortInterface",
    "files": "FilesPortInterface",
    "email": "EmailPortInterface",
    "sms": "SmsPortInterface",
    "messaging": "MessagingPortInterface",
    "config_store": "ConfigStorePortInterface",
    "cache": "CachePortInterface",
    "bus": "BusPortInterface",
    "blob": "BlobPortInterface",
    "siem": "SiemPortInterface",
}


def test_build_app_wraps_every_surface_port() -> None:
    tree = ast.parse(Path(inspect.getfile(BootstrapSupport)).read_text(encoding="utf-8"))
    (call,) = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "AppResources"
    )
    bound = {k.arg: ast.unparse(k.value) for k in call.keywords if k.arg in _PORTS}

    assert set(bound) == set(_PORTS)
    for name, protocol in _PORTS.items():
        assert bound[name].startswith(f"surfaces.wrap('{name}', "), name
        assert bound[name].endswith(f", {protocol})"), name


@pytest.mark.integration
@pytest.mark.usefixtures("_a_freshly_migrated_database")
async def test_a_surface_call_is_collected_by_the_meter() -> None:
    async with BootstrapSupport.build_app() as resources:
        assert isinstance(resources.cache, MeasuredSurface)
        assert isinstance(resources.cache, CachePortInterface)
        await resources.cache.set("k", "v")
        assert await resources.cache.get("k") == "v"
        (meter,) = (s for s in resources.measurement_sources if isinstance(s, SurfaceMeter))
        found = await meter.collect()

    assert [(m.subject.kind, m.subject.name) for m in found] == [
        (SubjectKind.SURFACE, "cache.get"),
        (SubjectKind.SURFACE, "cache.set"),
    ]


def test_the_notification_service_sends_through_measured_surfaces() -> None:
    tree = ast.parse(Path(inspect.getfile(BootstrapSupport)).read_text(encoding="utf-8"))
    (call,) = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "NotificationService"
        if any(k.arg == "messaging" and "selected" in ast.unparse(k.value) for k in node.keywords)
    )
    bound = {k.arg: ast.unparse(k.value) for k in call.keywords}

    for name in ("messaging", "email", "sms"):
        assert bound[name].startswith(f"surfaces.wrap('{name}', "), name


@pytest.mark.integration
@pytest.mark.usefixtures("_a_freshly_migrated_database")
async def test_build_app_publishes_a_replayed_notification_once() -> None:
    cfg = VibeyConfig(
        surfaces=SurfacesConfig(transport="direct"),
        project=ProjectConfig(name="demo"),
        messaging=MessagingConfig(room_id="!ops:matrix.test"),
    )
    async with BootstrapSupport.build_app(config=cfg) as resources:
        project_id = uuid4()
        for _ in range(2):
            await resources.notifications.notify(
                project_id=project_id,
                kind="run_completed",
                title="Run Completed",
                message="done",
                config={"notifications": {"enabled": True}},
            )
        messaging = resources.messaging
        assert isinstance(messaging, MeasuredSurface)
        assert isinstance(messaging.inner, InMemoryMessaging)
        assert len(messaging.inner.sent) == 1


# -- the test harness's composition (#461) ----------------------------------------------------


def _harness_environ(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {"HOME": str(tmp_path), "VIBEY_HARNESS_STATE_DIR": str(tmp_path / "state"), **extra}


async def test_build_test_harness_composes_a_local_client(tmp_path: Path) -> None:
    harness = HarnessComposition.from_sources(None, _harness_environ(tmp_path))
    client = await harness.client()
    assert isinstance(client, LocalHarnessClient)
    assert client._spawner._argv_prefix == (  # type: ignore[attr-defined]
        sys.executable,
        "-m",
        "vibey",
        "test-harness",
        "execute",
        "--request-file",
    )
    assert (tmp_path / "state" / "requests").is_dir()
    assert harness.announcement == "backend=local (auto: no [bus] amqp_url is configured)"
    assert harness.config_path is None
    assert harness.requester.endswith(f"@{harness.settings.instance}:{os.getpid()}")


URL = "amqp://broker.invalid/"


def _queued_harness(
    tmp_path: Path, broker: InMemoryAmqpClient, *, url: str | None = URL, **extra: str
) -> HarnessComposition:
    environ = _harness_environ(tmp_path, **extra)
    if url is not None:
        environ["VIBEY_BUS_AMQP_URL"] = url
    return HarnessComposition(
        settings=TestHarnessSettings.from_sources(None, environ),
        environ=environ,
        clock=FakeClock(),
        amqp_factory=lambda _url: broker,
    )


async def test_auto_without_a_url_is_local_and_says_why(tmp_path: Path) -> None:
    harness = HarnessComposition.from_sources(
        None,
        _harness_environ(tmp_path, VIBEY_HARNESS_BACKEND="auto"),
        config_path=tmp_path / "vibey.toml",
    )
    assert isinstance(await harness.client(), LocalHarnessClient)
    assert harness.announcement == "backend=local (auto: no [bus] amqp_url is configured)"
    assert harness.config_path == tmp_path / "vibey.toml"


async def test_auto_without_a_consumer_is_local_and_says_why(tmp_path: Path) -> None:
    broker = InMemoryAmqpClient()
    harness = _queued_harness(tmp_path, broker)
    queue = harness.names().request_queue()
    assert isinstance(await harness.client(), LocalHarnessClient)
    assert harness.announcement == f"backend=local (auto: no harness service has declared {queue})"

    again = _queued_harness(tmp_path, broker)
    await again.topology().declare()
    assert isinstance(await again.client(), LocalHarnessClient)
    assert again.announcement == f"backend=local (auto: no harness service consumes {queue})"


async def test_auto_with_a_consumer_is_rabbitmq(tmp_path: Path) -> None:
    broker = InMemoryAmqpClient()
    harness = _queued_harness(tmp_path, broker)
    service = harness.service()
    await service.start()
    client = await harness.client()
    assert isinstance(client, AmqpHarnessClient)
    assert harness.announcement is None
    assert await harness.client() is client
    await service.stop(grace_seconds=1)


async def test_rabbitmq_without_a_url_names_both_remedies(tmp_path: Path) -> None:
    harness = _queued_harness(
        tmp_path, InMemoryAmqpClient(), url=None, VIBEY_HARNESS_BACKEND="rabbitmq"
    )
    with pytest.raises(TestHarnessNotConfigured, match="VIBEY_HARNESS_BACKEND=local"):
        await harness.client()


async def test_the_harness_service_needs_a_url_and_uses_the_injected_broker(
    tmp_path: Path,
) -> None:
    broker = InMemoryAmqpClient()
    with pytest.raises(TestHarnessNotConfigured, match="VIBEY_BUS_AMQP_URL"):
        _queued_harness(tmp_path, broker, url=None).service()
    service = _queued_harness(tmp_path, broker).service()
    await service.start()
    assert await broker.consumer_count(_queued_harness(tmp_path, broker).names().request_queue())
    await service.stop(grace_seconds=1)


async def test_aclose_closes_the_broker_client(tmp_path: Path) -> None:
    broker = InMemoryAmqpClient()
    harness = _queued_harness(tmp_path, broker, VIBEY_HARNESS_BACKEND="rabbitmq")
    await harness.client()
    await harness.aclose()
    await harness.aclose()
    with pytest.raises(AmqpNotConnected):
        await broker.consumer_count("any")


async def test_the_default_broker_factory_builds_the_family_client(tmp_path: Path) -> None:
    environ = _harness_environ(tmp_path, VIBEY_BUS_AMQP_URL=URL, VIBEY_BUS_PREFIX="other")
    harness = HarnessComposition.from_sources(None, environ)
    assert harness.names().exchange() == "other.tests"
    assert isinstance(harness.topology(), TestHarnessTopology)
    assert isinstance(harness._amqp, AmqpClient)
    await harness.aclose()


async def test_test_harness_pieces_are_built_once(tmp_path: Path) -> None:
    harness = HarnessComposition.from_sources(None, _harness_environ(tmp_path))
    for piece in (
        harness.store,
        harness.lock,
        harness.digest,
        harness.probe,
        harness.reuse,
        harness.builder,
        harness.fast_path,
        harness.instance,
    ):
        assert piece() is piece()
    assert await harness.client() is await harness.client()
    assert harness.fast_path("rabbitmq") is not harness.fast_path("local")


def test_test_harness_instance_is_wired_with_the_settings(tmp_path: Path) -> None:
    harness = HarnessComposition.from_sources(None, _harness_environ(tmp_path))
    measured = harness.instance("rabbitmq")
    assert isinstance(measured, MeasuringHarnessInstance)
    instance = measured._inner
    assert isinstance(instance, HarnessInstance)
    assert instance._backend == "rabbitmq"
    assert instance._pid == os.getpid()
    assert instance._settings is harness.settings
    assert instance._clock is harness.clock


def test_test_harness_composition_satisfies_its_interface(tmp_path: Path) -> None:
    real = HarnessComposition.from_sources(None, _harness_environ(tmp_path))
    assert isinstance(real, HarnessCompositionInterface)
    assert isinstance(InMemoryHarnessComposition(), HarnessCompositionInterface)


async def test_the_in_memory_composition_answers_over_the_fakes() -> None:
    harness = InMemoryHarnessComposition()
    client = await harness.client()
    assert client is await harness.client()
    assert harness.client_calls == 2
    assert harness.instance() is harness.instance("rabbitmq")
    assert harness.store() is harness.store()
    assert harness.fast_path() is harness.fast_path("local")
    failing = InMemoryHarnessComposition(fail_client=TestHarnessNotConfigured("cue"))
    with pytest.raises(TestHarnessNotConfigured, match="cue"):
        await failing.client()


def test_the_harness_instance_is_measured_into_its_state_dir(tmp_path: Path) -> None:
    harness = HarnessComposition.from_sources(None, _harness_environ(tmp_path))
    instance = harness.instance()
    assert isinstance(instance, MeasuringHarnessInstance)
    assert instance._measurements.path == tmp_path / "state" / "measurements.jsonl"  # type: ignore[attr-defined]
    assert instance._store is harness.store()
    assert instance._clock is harness.clock


ROUTE_VARIABLES = ("VIBEY_HARNESS_ROUTE", "VIBEY_HARNESS_WAIT_SECONDS")


async def _engine_environments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, toml: str
) -> dict[EngineId, dict[str, str]]:
    """What a paid and a local engine session of a composed worker would be given."""
    config_file = tmp_path / "vibey.toml"
    config_file.write_text(toml)
    monkeypatch.setenv("VIBEY_FEATURE_QWENLOOP", "true")
    config = ConfigLoader.load_config_from_path(config_file, os.environ)
    async with InMemoryApp(config=config).open_app() as resources:
        project = await resources.projects.create("routed", tmp_path, max_cycles=3, config={})
        _, adapters, _ = BootstrapSupport._worker_engine_adapters(resources, project, None)
    built = {
        engine: cast(LoopProcessAdapter, adapters[engine])
        for engine in (EngineId.CLAUDELOOP, EngineId.QWENLOOP)
    }
    return {
        engine: built[engine]
        .environment.environment(
            built[engine].descriptor,
            overlay={**built[engine].routing_overlay, **built[engine].env_overlay},
            python_env=built[engine].python_env,
        )
        .build()
        for engine in built
    }


async def test_engines_carry_the_route_when_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ROUTE_VARIABLES:
        monkeypatch.delenv(name, raising=False)

    environments = await _engine_environments(
        tmp_path,
        monkeypatch,
        '[project]\nname = "routed"\n[test_harness]\nroute_engines = "queue"\n'
        "engine_wait_seconds = 90\n",
    )

    for environment in environments.values():
        assert [environment[name] for name in ROUTE_VARIABLES] == ["queue", "90"]


async def test_engines_carry_the_queue_route_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ROUTE_VARIABLES:
        monkeypatch.delenv(name, raising=False)

    environments = await _engine_environments(tmp_path, monkeypatch, '[project]\nname = "plain"\n')

    for environment in environments.values():
        assert [environment[name] for name in ROUTE_VARIABLES] == ["queue", "110"]


async def test_the_off_route_changes_no_engine_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VIBEY_HARNESS_ROUTE", "queue")
    monkeypatch.setenv("VIBEY_HARNESS_WAIT_SECONDS", "110")

    environments = await _engine_environments(
        tmp_path, monkeypatch, '[project]\nname = "plain"\n[test_harness]\nroute_engines = "off"\n'
    )

    for environment in environments.values():
        assert not set(ROUTE_VARIABLES) & set(environment)


def test_gate_logs_are_kept_in_the_users_state_folder(tmp_path: Path) -> None:
    assert BootstrapSupport.gate_log_dir({"XDG_STATE_HOME": str(tmp_path)}) == (
        tmp_path / "vibey" / "gate-logs"
    )
    assert BootstrapSupport.gate_log_dir({}) == (
        Path.home() / ".local" / "state" / "vibey" / "gate-logs"
    )
