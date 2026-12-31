# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from sqlalchemy import func, select

from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.bootstrap.engine.models.persistence import Persistence
from vibey.bootstrap.engine.models.unsupported_postgres_version import UnsupportedPostgresVersion
from vibey.bootstrap.engine.services.interfaces.postgres_resources_factory_interface import (
    PostgresResourcesFactoryInterface,
)
from vibey.bootstrap.engine.services.job_wakeup_opener import JobWakeupOpener
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.infrastructure.engine.controllers.postgres_web_audit import PostgresWebAudit
from vibey.infrastructure.engine.models.database_endpoints import DatabaseEndpoints
from vibey.infrastructure.engine.models.postgres_failover_store import PostgresFailoverStore
from vibey.infrastructure.engine.repositories.interfaces.postgres_orm_interface import (
    PostgresOrmInterface,
)
from vibey.infrastructure.engine.repositories.ledger_guard_inspector import LedgerGuardInspector
from vibey.infrastructure.engine.repositories.migration_catalog import MigrationCatalog
from vibey.infrastructure.engine.repositories.postgres_acp_session_repository import (
    PostgresAcpSessionRepository,
)
from vibey.infrastructure.engine.repositories.postgres_advisory_lock import PostgresAdvisoryLock
from vibey.infrastructure.engine.repositories.postgres_build_ledger import PostgresBuildLedger
from vibey.infrastructure.engine.repositories.postgres_deployment_start_store import (
    PostgresDeploymentStartStore,
)
from vibey.infrastructure.engine.repositories.postgres_design_ledger import PostgresDesignLedger
from vibey.infrastructure.engine.repositories.postgres_design_skip_store import (
    PostgresDesignSkipStore,
)
from vibey.infrastructure.engine.repositories.postgres_engine_dispatch_store import (
    PostgresEngineDispatchStore,
)
from vibey.infrastructure.engine.repositories.postgres_engine_health_repository import (
    PostgresEngineHealthRepository,
)
from vibey.infrastructure.engine.repositories.postgres_gate_notice_store import (
    PostgresGateNoticeStore,
)
from vibey.infrastructure.engine.repositories.postgres_handoff_repository import (
    PostgresHandoffRepository,
)
from vibey.infrastructure.engine.repositories.postgres_human_gate_repository import (
    PostgresHumanGateRepository,
)
from vibey.infrastructure.engine.repositories.postgres_job_failure_history import (
    PostgresJobFailureHistory,
)
from vibey.infrastructure.engine.repositories.postgres_job_priority_store import (
    PostgresJobPriorityStore,
)
from vibey.infrastructure.engine.repositories.postgres_job_repository import PostgresJobRepository
from vibey.infrastructure.engine.repositories.postgres_ledger_repository import (
    PostgresLedgerRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_search_repository import (
    PostgresLedgerSearchRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ledger_segment_store import (
    PostgresLedgerSegmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_migrator import PostgresMigrator
from vibey.infrastructure.engine.repositories.postgres_orm import PostgresOrm
from vibey.infrastructure.engine.repositories.postgres_pairing_ledger import PostgresPairingLedger
from vibey.infrastructure.engine.repositories.postgres_project_abandonment_store import (
    PostgresProjectAbandonmentStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_budget_store import (
    PostgresProjectBudgetStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_config_store import (
    PostgresProjectConfigStore,
)
from vibey.infrastructure.engine.repositories.postgres_project_repository import (
    PostgresProjectRepository,
)
from vibey.infrastructure.engine.repositories.postgres_queue_reap_store import (
    PostgresQueueReapStore,
)
from vibey.infrastructure.engine.repositories.postgres_review_ledger import PostgresReviewLedger
from vibey.infrastructure.engine.repositories.postgres_rotation_cursor_repository import (
    PostgresRotationCursorRepository,
)
from vibey.infrastructure.engine.repositories.postgres_surface_dead_letter_repository import (
    PostgresSurfaceDeadLetterRepository,
)
from vibey.infrastructure.engine.repositories.postgres_surface_operation_repository import (
    PostgresSurfaceOperationRepository,
)
from vibey.infrastructure.engine.repositories.postgres_ultra_control_store import (
    PostgresUltraControlStore,
)
from vibey.infrastructure.engine.repositories.schema_preparer import SchemaPreparer
from vibey.infrastructure.engine.services.interfaces.migrator_interface import MigratorInterface
from vibey.infrastructure.engine.services.interfaces.schema_preparer_interface import (
    SchemaPreparerInterface,
)
from vibey.infrastructure.engine.services.postgres import Postgres


class PostgresResourcesFactory(PostgresResourcesFactoryInterface):
    """The production persistence: one `AsyncEngine`, its schema prepared, every repository
    over it. An injected `orm` belongs to its caller and is not disposed here."""

    def __init__(
        self,
        *,
        database_url: Callable[[], str],
        orm_factory: Callable[[str], PostgresOrmInterface] = PostgresOrm.from_dsn,
        orm: PostgresOrmInterface | None = None,
    ) -> None:
        self._database_url = database_url
        self._orm_factory = orm_factory
        self._orm = orm

    @asynccontextmanager
    async def open(
        self,
        url: str | None,
        *,
        notifications: NotificationSinkInterface,
        telemetry: RepositoryTelemetryInterface,
        reap_thresholds: ReapThresholds,
    ) -> AsyncIterator[Persistence]:
        # Read before the engine is built, so a bad VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS
        # fails the start before anything touches the database.
        migrator: MigratorInterface = PostgresMigrator.from_environ(os.environ)
        # The application role's DSN only: build_app never reads the owner's (ADR-0055).
        endpoints = DatabaseEndpoints(app_url=url or self._database_url())
        # Lazy: the engine connects on first use, which is the version probe.
        orm = self._orm if self._orm is not None else self._orm_factory(endpoints.app_url)
        try:
            async with orm.connect() as conn:
                server_version_num = await conn.scalar(
                    select(func.current_setting("server_version_num"))
                )
            server_version = Postgres.parse_postgres_server_version(server_version_num)
            if server_version is None or not server_version.supported:
                raise UnsupportedPostgresVersion(server_version_num)
            # Migrate when this role may (a single-DSN install), else verify; then ask, as the application, whether it could rewrite the
            # ledger (ADR-0055). A single-DSN install still starts -- an upgrade never
            # strands one -- but the worker says so at every start (not every CLI
            # command, whose stdout may be JSON), and `vibey doctor` fails on it.
            preparer: SchemaPreparerInterface = SchemaPreparer(
                migrator=migrator, inspector=LedgerGuardInspector()
            )
            # Autocommit, so the inspector's own transaction is the only one open: it
            # reads the catalogs over the driver connection under the engine's.
            async with orm.autocommit() as conn:
                driver = (await conn.get_raw_connection()).driver_connection
                guard = await preparer.prepare(
                    driver, endpoints, MigrationCatalog.packaged().migrations()
                )

            projects = PostgresProjectRepository(orm, notifications=notifications)
            ledger = PostgresLedgerRepository(orm, telemetry=telemetry)
            yield Persistence(
                projects=projects,
                ledger=ledger,
                jobs=PostgresJobRepository(
                    orm,
                    reaper=PostgresQueueReapStore(orm, thresholds=reap_thresholds),
                    telemetry=telemetry,
                ),
                gates=PostgresHumanGateRepository(orm, telemetry=telemetry),
                design_ledger=PostgresDesignLedger(ledger),
                build_ledger=PostgresBuildLedger(ledger),
                review_ledger=PostgresReviewLedger(ledger),
                deploy_review_ledger=PostgresReviewLedger(ledger, phase=Phase.DEPLOY_REVIEW),
                ledger_search=PostgresLedgerSearchRepository(orm),
                engine_health_repo=PostgresEngineHealthRepository(orm),
                rotation_cursors=PostgresRotationCursorRepository(orm),
                handoffs=PostgresHandoffRepository(orm),
                integration_lock=PostgresAdvisoryLock(orm),
                wakeup=JobWakeupOpener(endpoints.app_url),
                gate_notice_store=PostgresGateNoticeStore(orm),
                job_failures=PostgresJobFailureHistory(orm),
                job_priorities=PostgresJobPriorityStore(orm),
                budgets=PostgresProjectBudgetStore(orm),
                abandonments=PostgresProjectAbandonmentStore(orm, projects=projects),
                settings_store=PostgresProjectConfigStore(
                    orm, projects=projects, queue=PostgresJobRepository(orm)
                ),
                design_skips=PostgresDesignSkipStore(
                    orm, projects=projects, queue=PostgresJobRepository(orm)
                ),
                deployment_starts=PostgresDeploymentStartStore(
                    orm, projects=projects, queue=PostgresJobRepository(orm)
                ),
                ultra_controls=PostgresUltraControlStore(orm),
                queue_reap_store=PostgresQueueReapStore(orm, thresholds=reap_thresholds),
                engine_dispatch_store=PostgresEngineDispatchStore(orm),
                failover_store=PostgresFailoverStore(orm),
                pairing_ledger=PostgresPairingLedger(orm),
                acp_session_repository=PostgresAcpSessionRepository(orm),
                web_audit=PostgresWebAudit(orm),
                ledger_guard=guard,
                ledger_segments=PostgresLedgerSegmentStore(orm),
                orm=orm,
                surface_operations=PostgresSurfaceOperationRepository(orm),
                surface_dead_letters=PostgresSurfaceDeadLetterRepository(orm),
            )
        finally:
            if self._orm is None:
                await orm.dispose()
