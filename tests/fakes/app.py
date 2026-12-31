# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory app: `build_app` composed over fakes sharing one queue, project table and
ledger (#425)."""

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from tests.fakes.build import InMemoryIntegrationLock
from tests.fakes.dispatch import InMemoryEngineDispatchStore
from tests.fakes.engines import FakeEngineHealthRepository, FakeRotationCursorRepository
from tests.fakes.hub_stores import (
    InMemoryAcpSessionRepository,
    InMemoryPairingLedger,
    InMemoryWebAudit,
)
from tests.fakes.ledger import InMemoryHandoffStore, LedgerViews
from tests.fakes.ledger_publication import InMemoryLedgerSearch
from tests.fakes.ledger_repository import InMemoryLedgerRepository
from tests.fakes.ledger_segments import FaultableLedgerSegmentStore
from tests.fakes.observability import RecordingNotificationSink
from tests.fakes.operations import (
    InMemoryDeploymentStartStore,
    InMemoryDesignSkipStore,
    InMemoryFailoverStore,
    InMemoryGateNoticeStore,
    InMemoryJobFailureHistory,
    InMemoryJobPriorityStore,
    InMemoryProjectAbandonmentStore,
    InMemoryProjectBudgetStore,
    InMemoryProjectConfigStore,
    InMemoryUltraControlStore,
)
from tests.fakes.orm import FakeOrm
from tests.fakes.project_events import ProjectEvents
from tests.fakes.projects import InMemoryProjectRepository
from tests.fakes.queue import (
    FakeHumanGateRepository,
    FakeJobRepository,
    InMemoryJobReadyNotifier,
    InMemoryJobWakeupOpener,
    InMemoryQueueStore,
)
from tests.fakes.queue_reap import InMemoryQueueReapStore
from tests.fakes.surface_records import (
    InMemorySurfaceDeadLetterRepository,
    InMemorySurfaceOperationRepository,
)
from tests.fakes.system import FakeClock
from vibey.application.engine.services.interfaces.notification_sink_interface import (
    NotificationSinkInterface,
)
from vibey.application.engine.services.interfaces.repository_telemetry_interface import (
    RepositoryTelemetryInterface,
)
from vibey.bootstrap.engine.models.app_resources import AppResources
from vibey.bootstrap.engine.models.persistence import Persistence
from vibey.bootstrap.engine.services.bootstrap_support import BootstrapSupport
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.cli.engine.services.cli_composition import CliComposition
from vibey.domain.engine.models.reap_thresholds import ReapThresholds
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.repositories.ledger_guard_status import LedgerGuardStatus


class InMemoryResourcesFactory:
    """Implements `ResourcesFactoryInterface`: one persistence, kept for the factory's life."""

    def __init__(self, clock: FakeClock | SystemClock | None = None) -> None:
        self.clock = clock or FakeClock()
        """The one clock every store stamps its rows with."""
        self._persistence: Persistence | None = None

    @classmethod
    def wired(cls) -> Persistence:
        """A fresh persistence outside any app, for a test of one store."""
        return cls._wire(RecordingNotificationSink(), ReapThresholds(), FakeClock())

    @property
    def persistence(self) -> Persistence:
        assert self._persistence is not None, "the factory has not been opened"
        return self._persistence

    @asynccontextmanager
    async def open(
        self,
        url: str | None,
        *,
        notifications: NotificationSinkInterface,
        telemetry: RepositoryTelemetryInterface,
        reap_thresholds: ReapThresholds,
    ) -> AsyncIterator[Persistence]:
        if url is not None and not url.startswith("memory:"):
            raise ValueError(f"this factory keeps everything in memory; it cannot open {url!r}")
        if self._persistence is None:
            self._persistence = self._wire(notifications, reap_thresholds, self.clock)
        yield self._persistence

    @staticmethod
    def _wire(
        notifications: NotificationSinkInterface,
        reap_thresholds: ReapThresholds,
        clock: FakeClock | SystemClock,
    ) -> Persistence:
        notifier = InMemoryJobReadyNotifier()
        ledger = InMemoryLedgerRepository(projects=None)
        queue = InMemoryQueueStore(clock=clock, on_ready=notifier.notify, ledger=ledger)
        projects = InMemoryProjectRepository(
            clock=clock, ledger=ledger, notifications=notifications
        )
        jobs = FakeJobRepository(store=queue)
        gates = FakeHumanGateRepository(store=queue)
        events = ProjectEvents(projects, ledger, clock)
        return Persistence(
            projects=projects,
            jobs=jobs,
            gates=gates,
            ledger=ledger,
            design_ledger=LedgerViews.design(ledger),
            build_ledger=LedgerViews.build(ledger),
            review_ledger=LedgerViews.review(ledger),
            deploy_review_ledger=LedgerViews.review(ledger),
            ledger_search=InMemoryLedgerSearch(ledger),
            engine_health_repo=FakeEngineHealthRepository(),
            rotation_cursors=FakeRotationCursorRepository(),
            handoffs=InMemoryHandoffStore(),
            integration_lock=InMemoryIntegrationLock(),
            wakeup=InMemoryJobWakeupOpener(notifier),
            gate_notice_store=InMemoryGateNoticeStore(events),
            job_failures=InMemoryJobFailureHistory(events),
            job_priorities=InMemoryJobPriorityStore(events, queue),
            budgets=InMemoryProjectBudgetStore(events),
            abandonments=InMemoryProjectAbandonmentStore(events, queue),
            settings_store=InMemoryProjectConfigStore(events, queue),
            design_skips=InMemoryDesignSkipStore(events, queue),
            deployment_starts=InMemoryDeploymentStartStore(events, queue),
            ultra_controls=InMemoryUltraControlStore(events),
            queue_reap_store=InMemoryQueueReapStore(
                events, queue, gates, thresholds=reap_thresholds
            ),
            engine_dispatch_store=InMemoryEngineDispatchStore(events, queue),
            failover_store=InMemoryFailoverStore(events),
            pairing_ledger=InMemoryPairingLedger(events),
            acp_session_repository=InMemoryAcpSessionRepository(),
            web_audit=InMemoryWebAudit(events),
            ledger_guard=LedgerGuardStatus(role="memory"),
            ledger_segments=FaultableLedgerSegmentStore(),
            orm=FakeOrm(),
            surface_operations=InMemorySurfaceOperationRepository(clock),
            surface_dead_letters=InMemorySurfaceDeadLetterRepository(clock),
        )


class InMemoryApp:
    """One in-memory vibey: `open_app()` composes `build_app` over the same stores each time."""

    def __init__(
        self,
        factory: InMemoryResourcesFactory | None = None,
        config: VibeyConfig | None = None,
    ) -> None:
        self.factory = factory or InMemoryResourcesFactory()
        self._config = config

    def open_app(self) -> AbstractAsyncContextManager[AppResources]:
        return BootstrapSupport.build_app(
            url="memory://", config=self._config, resources_factory=self.factory
        )

    def composition(self, **collaborators: Any) -> CliComposition:
        """The CLI's composition over this app; `collaborators` are its other fields."""
        return CliComposition(open_app=self.open_app, **collaborators)
